"""Fund-manager views: portfolio risk per fund, and a borrower profile (financial trend, ratings, events, funds holding it)."""

from collections import defaultdict

from app.db.models import (
    Borrower, BorrowerEvent, CreditRating, FinancialStatement, Fund, FundHolding, Instrument, Prediction, Sector,
)
from app.extensions import db
from app.services.ranking_service import latest_run

BANDS = ["Critical", "High", "Medium", "Low"]
WATCH = {"Critical", "High", "Medium"}


def _f(v):
    return None if v is None else float(v)


def latest_ratings() -> dict[int, str]:
    """borrower_id -> most recent rating."""
    rows = db.session.execute(
        db.select(CreditRating.borrower_id, CreditRating.rating).order_by(CreditRating.action_date, CreditRating.id)
    ).all()
    return {bid: rating for bid, rating in rows}  # later rows overwrite earlier ones


def _predictions() -> dict[int, Prediction]:
    run = latest_run()
    if run is None:
        return {}
    rows = db.session.execute(db.select(Prediction).where(Prediction.scoring_run_id == run.id)).scalars()
    return {p.borrower_id: p for p in rows}


def _holdings(fund_id: int):
    """(as_of_date, [(Borrower, sector name, weight_pct, market_value)]) for the fund's latest holdings date, per borrower."""
    as_of = db.session.scalar(db.select(db.func.max(FundHolding.as_of_date)).where(FundHolding.fund_id == fund_id))
    if as_of is None:
        return None, []
    rows = db.session.execute(
        db.select(Borrower, Sector.name, db.func.sum(FundHolding.weight_pct), db.func.sum(FundHolding.market_value))
        .join(Instrument, Instrument.borrower_id == Borrower.id)
        .join(FundHolding, FundHolding.instrument_id == Instrument.id)
        .outerjoin(Sector, Sector.id == Borrower.sector_id)
        .where(FundHolding.fund_id == fund_id, FundHolding.as_of_date == as_of)
        .group_by(Borrower.id, Sector.name)
    ).all()
    return as_of, rows


def _summary(holdings: list[dict]) -> dict:
    scored = [h for h in holdings if h["pd_3m"] is not None]
    w_scored = sum(h["weight_pct"] for h in scored)
    return {
        "issuers": len(holdings),
        "invested_pct": round(sum(h["weight_pct"] for h in holdings), 2),
        "weighted_pd": (sum(h["weight_pct"] * h["pd_3m"] for h in scored) / w_scored) if w_scored else None,
        "high_critical_pct": round(sum(h["weight_pct"] for h in scored if h["risk_band"] in ("High", "Critical")), 2),
        "watchlist_count": sum(1 for h in scored if h["risk_band"] in WATCH),
        "in_default_pct": round(sum(h["weight_pct"] for h in holdings if h["status"] != "active"), 2),
    }


def list_funds() -> list[dict]:
    out = []
    for fund in db.session.execute(db.select(Fund).order_by(Fund.name)).scalars():
        detail = fund_portfolio(fund.id)
        out.append({"id": fund.id, "name": fund.name, "category": fund.category, **{k: detail[k] for k in ("as_of_date", "summary")}})
    return out


def fund_portfolio(fund_id: int) -> dict | None:
    fund = db.session.get(Fund, fund_id)
    if fund is None:
        return None
    preds, ratings = _predictions(), latest_ratings()
    as_of, rows = _holdings(fund_id)
    holdings = []
    for b, sector, weight, value in rows:
        p = preds.get(b.id)
        w = _f(weight) or 0.0
        pd_ = p.pd_3m if p else None
        holdings.append({
            "borrower_code": b.borrower_code, "borrower": b.name, "sector": sector, "status": b.status,
            "rating": ratings.get(b.id), "weight_pct": round(w, 2),
            "pd_3m": pd_, "risk_band": p.risk_band if p else None, "rank": p.risk_rank if p else None,
            "contribution": (w * pd_) if pd_ is not None else None,  # weight x PD: share of expected defaults
            "top_reasons": [r["text"] for r in (p.top_reasons or [])] if p else [],
        })
    holdings.sort(key=lambda h: (h["contribution"] is None, -(h["contribution"] or 0), -h["weight_pct"]))

    by_band = [{"band": band, "weight_pct": round(sum(h["weight_pct"] for h in holdings if h["risk_band"] == band), 2),
                "count": sum(1 for h in holdings if h["risk_band"] == band)} for band in BANDS]
    defaulted = [h for h in holdings if h["risk_band"] is None]
    if defaulted:
        by_band.append({"band": "In default", "weight_pct": round(sum(h["weight_pct"] for h in defaulted), 2), "count": len(defaulted)})

    sectors = defaultdict(list)
    for h in holdings:
        sectors[h["sector"] or "Other"].append(h)
    by_sector = []
    for name, hs in sectors.items():
        scored = [h for h in hs if h["pd_3m"] is not None]
        ws = sum(h["weight_pct"] for h in scored)
        by_sector.append({"sector": name, "weight_pct": round(sum(h["weight_pct"] for h in hs), 2), "issuers": len(hs),
                          "avg_pd": (sum(h["weight_pct"] * h["pd_3m"] for h in scored) / ws) if ws else None})
    by_sector.sort(key=lambda s: -s["weight_pct"])

    run = latest_run()
    return {"fund": {"id": fund.id, "name": fund.name, "category": fund.category}, "as_of_date": as_of.isoformat() if as_of else None,
            "risk_as_of_date": run.as_of_date.isoformat() if run else None,
            "summary": _summary(holdings), "by_band": by_band, "by_sector": by_sector, "holdings": holdings}


LATEST_FIGURES = ["revenue", "ebitda", "ebit", "interest_expense", "cfo", "total_debt", "short_term_debt", "cash",
                  "gross_advances", "gross_npa_amount", "capital_funds", "risk_weighted_assets", "total_assets",
                  "alm_gap_1y_amount", "st_wholesale_borrowings", "total_borrowings"]
LENDER_FIGURES = set(LATEST_FIGURES[8:])


def borrower_profile(b: Borrower) -> dict:
    """Extra detail for the borrower page: financial trend, rating history, events, funds holding it, peers."""
    import pandas as pd
    from borrower_risk_ml.features import ratios

    rows = db.session.execute(
        db.select(FinancialStatement).where(FinancialStatement.borrower_id == b.id).order_by(FinancialStatement.period_end_date)
    ).scalars().all()
    amounts = ["revenue", "ebitda", "total_debt", "cash", "gross_advances", "gross_npa_amount"]
    financials = []
    if rows:
        raw = pd.DataFrame([{"borrower_id": b.id, "period_end_date": pd.Timestamp(r.period_end_date),
                             "available_date": pd.Timestamp(r.available_date),
                             **{c: _f(getattr(r, c)) for c in ratios.RAW_COLUMNS}} for r in rows])
        derived = ratios.derive(raw)
        for (_, d), r in zip(derived.iterrows(), rows):
            item = {"period_end_date": r.period_end_date.isoformat()}
            item.update({c: _f(getattr(r, c)) for c in amounts})
            item.update({c: (None if pd.isna(d[c]) else float(d[c])) for c in ratios.RATIO_COLUMNS})
            financials.append(item)
        financials = financials[-8:]

    figures = [c for c in LATEST_FIGURES if b.is_lender or c not in LENDER_FIGURES]
    latest_statement = None
    if rows:
        cur, prev = rows[-1], (rows[-2] if len(rows) > 1 else None)
        latest_statement = {
            "period_end_date": cur.period_end_date.isoformat(), "available_date": cur.available_date.isoformat(),
            "previous_period": prev.period_end_date.isoformat() if prev else None,
            "figures": [{"field": c, "value": _f(getattr(cur, c)), "previous": _f(getattr(prev, c)) if prev else None}
                        for c in figures if getattr(cur, c) is not None or (prev and getattr(prev, c) is not None)],
            "auditor_qualified_opinion": cur.auditor_qualified_opinion,
        }

    ratings = db.session.execute(
        db.select(CreditRating).where(CreditRating.borrower_id == b.id).order_by(CreditRating.action_date.desc()).limit(6)
    ).scalars().all()
    events = db.session.execute(
        db.select(BorrowerEvent).where(BorrowerEvent.borrower_id == b.id).order_by(BorrowerEvent.event_date.desc()).limit(8)
    ).scalars().all()

    held = []
    for fund in db.session.execute(db.select(Fund).order_by(Fund.name)).scalars():
        _, rows = _holdings(fund.id)
        for bb, _s, weight, _v in rows:
            if bb.id == b.id:
                held.append({"fund_id": fund.id, "fund": fund.name, "weight_pct": round(_f(weight) or 0, 2)})

    preds = _predictions()
    mine = preds.get(b.id)
    peers = [p.pd_3m for bid, p in preds.items() if bid != b.id and db.session.get(Borrower, bid).sector_id == b.sector_id]
    return {
        "rating": ratings[0].rating if ratings else None, "rating_outlook": ratings[0].outlook if ratings else None,
        "financials": financials, "latest_statement": latest_statement,
        "rating_history": [{"date": r.action_date.isoformat(), "rating": r.rating, "agency": r.agency, "outlook": r.outlook,
                            "action": r.action_type} for r in ratings],
        "events": [{"date": e.event_date.isoformat(), "type": e.event_type, "severity": e.severity,
                    "description": e.description} for e in events],
        "held_in": held,
        "universe_size": len(preds),
        "sector_avg_pd": (sum(peers) / len(peers)) if peers else None,
        "this_pd": mine.pd_3m if mine else None,
    }
