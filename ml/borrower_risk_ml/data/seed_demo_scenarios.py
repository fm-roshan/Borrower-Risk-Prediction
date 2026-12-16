"""Insert eight demo borrowers (B051-B058) that tell different risk stories: four aimed at High, four at Medium.

Each borrower gets eight quarters (Dec 2024 - Sep 2026) of reported figures, rating actions, a bond with market
data, share-price / promoter-pledge data, events and a fund holding, so every part of the dashboard has something
to show. The numbers are synthetic. Re-running does nothing for codes that already exist; --replace rebuilds them.

    python -m borrower_risk_ml.data.seed_demo_scenarios [--replace | --delete]
Then:  POST /api/pipeline/snapshots, /features, /score   (do not retrain: see docs/demo_scenarios.md)
"""

import argparse
from datetime import date, timedelta

import numpy as np
import pandas as pd
from sqlalchemy import text

from borrower_risk_ml.data.backfill_raw_financials import build_raw
from borrower_risk_ml.data.db import get_engine
from borrower_risk_ml.features import ratios

QUARTERS = [date(2024, 12, 31), date(2025, 3, 31), date(2025, 6, 30), date(2025, 9, 30), date(2025, 12, 31),
            date(2026, 3, 31), date(2026, 6, 30), date(2026, 9, 30)]
NOTCH = {"AAA": 1, "AA+": 2, "AA": 3, "AA-": 4, "A+": 5, "A": 6, "A-": 7, "BBB+": 8, "BBB": 9, "BBB-": 10,
         "BB+": 11, "BB": 12, "BB-": 13, "B+": 14, "B": 15, "B-": 16}
CODE = "B05"  # codes B051..B058

# ratio paths: (start, end) over the eight quarters; shape > 1 makes the deterioration accelerate late
SCENARIOS = [
    dict(code="B051", name="Kestrel Steel Ltd", sector="Steel", lender=False, story="High: leverage spiral",
         r=dict(d2e=(4.5, 9.5), cov=(2.8, 1.1), stc=(1.0, 3.8), cfo=(70, 25), margin=(16, 6), growth=(6, -14), rp=(8, 10)),
         audit=[0, 0, 0, 0, 0, 0, 1, 1], shape=1.4,
         ratings=[("2024-12-14", "A-", "stable", None, "assigned", -0.1), ("2025-08-20", "BBB", "negative", None, "downgrade", -0.3),
                  ("2026-01-18", "BB+", "negative", None, "downgrade", -0.5), ("2026-05-22", "BB", "negative", "watch_negative", "downgrade", -0.65),
                  ("2026-09-02", "B+", "negative", "watch_negative", "downgrade", -0.8)],
         events=[("2026-05-12", "delayed_filing", "medium", 21, "Quarterly results filed 21 days late"),
                 ("2026-08-14", "delayed_filing", "high", 38, "Quarterly results filed 38 days late"),
                 ("2026-06-03", "legal_case", "high", None, "Lender recovery suit filed"),
                 ("2026-07-09", "cfo_exit", "high", None, "CFO resigned")],
         spread=(220, 780), cover=(1.6, 1.05), trade=(15, 2), bidask=(25, 90), pledge=(20, 68), equity=(100, 55),
         fund=(2, 2.6)),
    dict(code="B052", name="Orvanta Realty Ltd", sector="Real Estate", lender=False, story="High: liquidity crunch",
         r=dict(d2e=(5.0, 8.0), cov=(2.0, 1.0), stc=(1.4, 4.5), cfo=(40, 5), margin=(20, 9), growth=(4, -18), rp=(12, 16)),
         audit=[0, 0, 0, 0, 0, 0, 0, 1], shape=1.5,
         ratings=[("2024-12-10", "BBB-", "stable", None, "assigned", -0.1), ("2025-10-05", "BB", "negative", None, "downgrade", -0.4),
                  ("2026-04-11", "B+", "negative", "watch_negative", "downgrade", -0.6), ("2026-08-28", "B-", "negative", "watch_negative", "downgrade", -0.85)],
         events=[("2026-07-02", "auditor_resignation", "high", None, "Statutory auditor resigned"),
                 ("2026-08-19", "legal_case", "high", None, "Operational creditor served a statutory demand notice"),
                 ("2026-05-20", "delayed_filing", "medium", 17, "Results filed 17 days late")],
         spread=(260, 840), cover=(1.5, 1.0), trade=(12, 1), bidask=(30, 110), pledge=(35, 75), equity=(100, 48),
         fund=(2, 2.2)),
    dict(code="B053", name="Lyvera Finance Ltd", sector="NBFC", lender=True, story="High: asset quality deterioration",
         r=dict(npa=(3.0, 10.5), car=(17, 10.3), alm=(-2, -16), whs=(30, 58), growth=(10, -4)),
         audit=[0] * 8, shape=1.3,
         ratings=[("2024-12-12", "A-", "stable", None, "assigned", 0.0), ("2025-12-15", "BBB", "negative", None, "downgrade", -0.3),
                  ("2026-04-20", "BB+", "negative", None, "downgrade", -0.5), ("2026-08-08", "BB+", "negative", "watch_negative", "downgrade", -0.7)],
         events=[("2026-06-15", "key_mgmt_exit", "high", None, "Managing director stepped down"),
                 ("2026-08-26", "delayed_filing", "medium", 19, "Results filed 19 days late"),
                 ("2026-04-02", "legal_case", "medium", None, "Regulator show-cause notice")],
         spread=(260, 650), cover=(1.4, 1.1), trade=(14, 3), bidask=(28, 75), pledge=(15, 45), equity=(100, 62),
         fund=(2, 2.4)),
    dict(code="B054", name="Dravix Textiles Ltd", sector="Textiles", lender=False, story="High: governance red flags",
         r=dict(d2e=(3.8, 5.6), cov=(3.0, 1.8), stc=(1.1, 2.4), cfo=(65, 40), margin=(14, 9), growth=(5, -5), rp=(8, 28)),
         audit=[0, 0, 0, 0, 0, 1, 1, 1], shape=1.2,
         ratings=[("2024-12-08", "BBB+", "stable", None, "assigned", -0.1), ("2026-02-10", "BB+", "negative", None, "downgrade", -0.5),
                  ("2026-08-12", "BB", "negative", "watch_negative", "downgrade", -0.75)],
         events=[("2026-03-18", "auditor_resignation", "high", None, "Statutory auditor resigned"),
                 ("2026-06-22", "cfo_exit", "high", None, "CFO resigned"),
                 ("2026-07-14", "key_mgmt_exit", "medium", None, "Chief risk officer left"),
                 ("2026-05-05", "legal_case", "high", None, "Related-party loan investigation")],
         spread=(300, 720), cover=(1.5, 1.15), trade=(10, 2), bidask=(30, 80), pledge=(30, 72), equity=(100, 58),
         fund=(2, 2.0)),
    dict(code="B055", name="Tolmera Telecom Ltd", sector="Telecom", lender=False, story="Medium: margin erosion",
         r=dict(d2e=(3.0, 5.0), cov=(3.5, 2.0), stc=(0.8, 1.8), cfo=(80, 55), margin=(24, 12), growth=(8, -1), rp=(5, 6)),
         audit=[0] * 8, shape=1.0,
         ratings=[("2024-12-06", "A", "stable", None, "assigned", 0.1), ("2025-12-14", "BBB+", "negative", None, "downgrade", -0.3),
                  ("2026-07-25", "BBB", "negative", None, "downgrade", -0.45)],
         events=[("2026-08-18", "delayed_filing", "medium", 12, "Results filed 12 days late")], spread=(140, 480), cover=(1.8, 1.4), trade=(18, 8), bidask=(20, 40), pledge=(12, 32), equity=(100, 60),
         fund=(1, 2.6)),
    dict(code="B056", name="Quenvora Power Ltd", sector="Power", lender=False, story="Medium: stress with one late filing",
         r=dict(d2e=(3.5, 4.4), cov=(3.0, 2.4), stc=(0.9, 1.7), cfo=(75, 55), margin=(22, 17), growth=(5, 0), rp=(6, 8)),
         audit=[0] * 8, shape=1.0,
         ratings=[("2024-12-09", "BBB+", "stable", None, "assigned", 0.0), ("2026-02-15", "BBB-", "negative", None, "downgrade", -0.3),
                  ("2026-08-25", "BB+", "negative", None, "downgrade", -0.45)],
         events=[("2026-08-05", "delayed_filing", "medium", 16, "Results filed 16 days late")],
         spread=(180, 460), cover=(1.7, 1.3), trade=(16, 6), bidask=(22, 45), pledge=(18, 30), equity=(100, 78),
         fund=(2, 2.2)),
    dict(code="B057", name="Aldessa Pharma Ltd", sector="Pharma", lender=False, story="Medium: strong numbers, governance event",
         r=dict(d2e=(1.8, 2.1), cov=(7.0, 6.2), stc=(0.5, 0.6), cfo=(95, 88), margin=(26, 24), growth=(9, 6), rp=(4, 5)),
         audit=[0, 0, 0, 0, 0, 0, 0, 1], shape=1.0,
         ratings=[("2024-12-05", "AA-", "stable", None, "assigned", 0.3), ("2026-08-30", "BBB", "negative", "watch_negative", "downgrade", -0.55)],
         events=[("2026-08-11", "legal_case", "high", None, "Product liability case filed against the company"),
                 ("2026-07-20", "key_mgmt_exit", "medium", None, "Head of quality left"),
                 ("2026-09-08", "delayed_filing", "medium", 14, "Results filed 14 days late")],
         spread=(90, 450), cover=(2.2, 1.9), trade=(20, 10), bidask=(15, 35), pledge=(5, 6), equity=(100, 85),
         fund=(3, 1.5)),
    dict(code="B058", name="Brenvik Small Finance Bank", sector="Small Finance Bank", lender=True, story="Medium: rising NPA",
         r=dict(npa=(2.5, 6.5), car=(18, 13), alm=(-2, -9), whs=(22, 40), growth=(14, 4)),
         audit=[0] * 8, shape=1.0,
         ratings=[("2024-12-11", "A", "stable", None, "assigned", 0.1), ("2025-12-17", "BBB+", "negative", None, "downgrade", -0.3),
                  ("2026-08-21", "BB+", "negative", None, "downgrade", -0.5)],
         events=[("2026-06-30", "key_mgmt_exit", "medium", None, "Chief financial officer stepped down")],
         spread=(200, 560), cover=(1.6, 1.3), trade=(15, 6), bidask=(25, 50), pledge=(10, 14), equity=(100, 80),
         fund=(1, 2.0)),
]


def path(start_end, shape=1.0, seed=0, noise=0.0):
    a, b = start_end
    rng = np.random.default_rng(seed)
    return [a + (b - a) * (i / 7) ** shape + (rng.normal(0, noise * abs(b - a)) if noise else 0) for i in range(8)]


def ratio_frame(sc: dict, borrower_id: int) -> pd.DataFrame:
    r, shape, seed = sc["r"], sc["shape"], int(sc["code"][1:])
    df = pd.DataFrame({
        "borrower_id": borrower_id, "period_end_date": pd.to_datetime(QUARTERS),
        "available_date": pd.to_datetime([q + timedelta(days=45) for q in QUARTERS]),
        "auditor_qualified_opinion": [bool(a) for a in sc["audit"]],
    })
    cols = {"d2e": "debt_to_ebitda", "cov": "interest_coverage", "stc": "st_debt_to_cash", "cfo": "cfo_to_ebitda_pct",
            "margin": "ebitda_margin_pct", "growth": "revenue_growth_yoy_pct", "rp": "related_party_pct_revenue",
            "npa": "gross_npa_pct", "car": "capital_adequacy_pct", "alm": "alm_gap_1y_pct", "whs": "st_wholesale_funding_pct"}
    for c in ratios.RATIO_COLUMNS:
        df[c] = np.nan
    for k, col in cols.items():
        if k in r:
            df[col] = path(r[k], shape, seed + len(k), noise=0.03)
    if sc["lender"]:
        df["related_party_pct_revenue"] = 3.0
    return df


def delete_codes(con, codes):
    ids = [r[0] for r in con.execute(text("SELECT id FROM borrowers WHERE borrower_code = ANY(:c)"), {"c": codes})]
    if not ids:
        return
    p = {"i": ids}
    inst = "(SELECT id FROM instruments WHERE borrower_id = ANY(:i))"
    for sql in [f"DELETE FROM fund_holdings WHERE instrument_id IN {inst}",
                f"DELETE FROM instrument_market_data WHERE instrument_id IN {inst}",
                "DELETE FROM predictions WHERE borrower_id = ANY(:i)",
                "DELETE FROM feature_values WHERE snapshot_id IN (SELECT id FROM borrower_snapshots WHERE borrower_id = ANY(:i))",
                "DELETE FROM scorecard_results WHERE snapshot_id IN (SELECT id FROM borrower_snapshots WHERE borrower_id = ANY(:i))",
                "DELETE FROM borrower_snapshots WHERE borrower_id = ANY(:i)",
                "DELETE FROM instruments WHERE borrower_id = ANY(:i)", "DELETE FROM credit_ratings WHERE borrower_id = ANY(:i)",
                "DELETE FROM borrower_events WHERE borrower_id = ANY(:i)", "DELETE FROM borrower_market_data WHERE borrower_id = ANY(:i)",
                "DELETE FROM financial_statements WHERE borrower_id = ANY(:i)", "DELETE FROM borrowers WHERE id = ANY(:i)"]:
        con.execute(text(sql), p)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--replace", action="store_true")
    ap.add_argument("--delete", action="store_true", help="remove the demo borrowers (before retraining the model) and stop")
    args = ap.parse_args()
    replace = args.replace
    engine = get_engine()
    codes = [s["code"] for s in SCENARIOS]
    if args.delete:
        with engine.begin() as con:
            delete_codes(con, codes)
        print(f"removed {', '.join(codes)} (if present)")
        return
    with engine.begin() as con:
        existing = [r[0] for r in con.execute(text("SELECT borrower_code FROM borrowers WHERE borrower_code = ANY(:c)"), {"c": codes})]
        if existing and not replace:
            print(f"{existing} already exist; use --replace to rebuild")
            return
        delete_codes(con, codes)
        sectors = dict(con.execute(text("SELECT name, id FROM sectors")).all())
        funds = [r[0] for r in con.execute(text("SELECT id FROM funds ORDER BY id"))]
        for sc in SCENARIOS:
            bid = con.execute(text("""INSERT INTO borrowers (borrower_code, name, sector_id, is_lender, country, status, created_at)
                VALUES (:c, :n, :s, :l, 'India', 'active', now()) RETURNING id"""),
                {"c": sc["code"], "n": sc["name"], "s": sectors[sc["sector"]], "l": sc["lender"]}).scalar()
            # reported figures, built from the ratio story
            raw = build_raw(ratio_frame(sc, bid), pd.DataFrame({"id": [bid], "is_lender": [sc["lender"]]}))
            if not sc["lender"]:
                # back-solving debt from a falling EBITDA makes debt shrink; borrowers under stress borrow more, not less
                d0 = raw["total_debt"].iloc[0]
                raw["total_debt"] = [round(d0 * (1 + 0.04 * i * (1.0 if sc["r"]["d2e"][1] > sc["r"]["d2e"][0] else 0.0)), 2)
                                     for i in range(len(raw))]
            raw["period_end_date"] = raw["period_end_date"].dt.date
            raw["available_date"] = raw["available_date"].dt.date
            raw = raw.astype(object).where(raw.notna(), None)
            raw.to_sql("financial_statements", con, if_exists="append", index=False, method="multi")
            # ratings
            for d, rating, outlook, watch, action, tone in sc["ratings"]:
                con.execute(text("""INSERT INTO credit_ratings (borrower_id, agency, rating, rating_notch, outlook, watch, action_type,
                    action_date, available_date, rationale_tone_score) VALUES (:b, 'AGENCY_A', :r, :n, :o, :w, :a, :d, :d, :t)"""),
                    {"b": bid, "r": rating, "n": NOTCH[rating], "o": outlook, "w": watch, "a": action, "d": d, "t": tone})
            # events
            for d, etype, sev, late, desc in sc["events"]:
                con.execute(text("""INSERT INTO borrower_events (borrower_id, event_type, event_date, available_date, days_late, severity,
                    description, source, created_at) VALUES (:b, :t, :d, :d, :l, :s, :x, 'demo scenario', now())"""),
                    {"b": bid, "t": etype, "d": d, "l": late, "s": sev, "x": desc})
            # one bond with quarterly market data
            inst = con.execute(text("""INSERT INTO instruments (isin, borrower_id, instrument_type, seniority, is_secured, coupon_pct,
                issue_date, maturity_date, currency) VALUES (:i, :b, 'NCD', 'senior', true, 9.25, '2024-06-15', '2029-06-15', 'INR')
                RETURNING id"""), {"i": f"INXD{sc['code']}01", "b": bid}).scalar()
            sp, cv, td, ba = (path(sc[k], sc["shape"]) for k in ("spread", "cover", "trade", "bidask"))
            for i, q in enumerate(QUARTERS):
                con.execute(text("""INSERT INTO instrument_market_data (instrument_id, as_of_date, available_date, price, ytm_pct, spread_bps,
                    modified_duration, collateral_cover, trading_days_per_month, bid_ask_bps)
                    VALUES (:i, :q, :q, :p, :y, :s, :m, :c, :t, :b)"""),
                    {"i": inst, "q": q, "p": round(100 - (sp[i] - 200) * 0.02, 2), "y": round(7.0 + sp[i] / 100, 4), "s": round(sp[i], 1),
                     "m": round(3.6 - 0.15 * i, 2), "c": round(cv[i], 2), "t": max(0, round(td[i])), "b": round(ba[i], 1)})
            pl, eq = path(sc["pledge"], sc["shape"]), path(sc["equity"], sc["shape"])
            for i, q in enumerate(QUARTERS):
                con.execute(text("""INSERT INTO borrower_market_data (borrower_id, as_of_date, available_date, equity_price, promoter_pledged_pct)
                    VALUES (:b, :q, :q, :e, :p)"""), {"b": bid, "q": q, "e": round(eq[i] * 10, 2), "p": round(pl[i], 2)})
            # fund holding at the latest holdings date
            fund_idx, weight = sc["fund"]
            con.execute(text("""INSERT INTO fund_holdings (fund_id, instrument_id, as_of_date, available_date, market_value, weight_pct)
                VALUES (:f, :i, '2026-09-30', '2026-10-10', :v, :w)"""),
                {"f": funds[fund_idx - 1], "i": inst, "v": round(weight * 40, 2), "w": weight})
    print(f"inserted {len(SCENARIOS)} scenario borrowers: {', '.join(codes)}")


if __name__ == "__main__":
    main()
