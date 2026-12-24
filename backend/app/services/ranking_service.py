"""Ranked risk queries for the dashboard (plan day 12): read the latest scoring run's predictions."""

from datetime import timedelta

from app.db.models import Borrower, Prediction, ScoringRun, Sector
from app.db.models._base import _utcnow
from app.extensions import db

NEW_FOR = timedelta(days=3)  # a borrower is tagged "new" for 3 days after it was added


def latest_run() -> ScoringRun | None:
    return db.session.execute(db.select(ScoringRun).order_by(ScoringRun.id.desc())).scalars().first()


def _row(p: Prediction, b: Borrower, sector: str | None) -> dict:
    return {
        "rank": p.risk_rank, "borrower_code": b.borrower_code, "borrower": b.name, "sector": sector,
        "as_of_date": p.as_of_date.isoformat(), "pd_3m": p.pd_3m, "risk_band": p.risk_band,
        "scorecard_score": p.scorecard_score, "top_reasons": [r["text"] for r in (p.top_reasons or [])],
        "model_version": p.model_version, "feature_version": p.feature_version, "scoring_run_id": p.scoring_run_id,
        "is_new": b.created_at is not None and _utcnow() - b.created_at < NEW_FOR,
    }


def ranked_borrowers(limit: int = 100, band: str | None = None) -> dict:
    run = latest_run()
    if run is None:
        return {"scoring_run_id": None, "count": 0, "items": []}
    q = (db.select(Prediction, Borrower, Sector.name).join(Borrower, Borrower.id == Prediction.borrower_id)
         .outerjoin(Sector, Sector.id == Borrower.sector_id).where(Prediction.scoring_run_id == run.id)
         .order_by(Prediction.risk_rank))
    if band:
        q = q.where(Prediction.risk_band == band)
    rows = db.session.execute(q.limit(limit)).all()
    return {"scoring_run_id": run.id, "as_of_date": run.as_of_date.isoformat(), "count": len(rows),
            "items": [_row(p, b, s) for p, b, s in rows]}


def borrower_history(borrower_id: int, limit: int = 20) -> list[dict]:
    rows = db.session.execute(
        db.select(Prediction).where(Prediction.borrower_id == borrower_id).order_by(Prediction.id.desc()).limit(limit)
    ).scalars()
    return [{"scoring_run_id": p.scoring_run_id, "as_of_date": p.as_of_date.isoformat(), "pd_3m": p.pd_3m,
             "risk_band": p.risk_band, "rank": p.risk_rank, "model_version": p.model_version,
             "top_reasons": p.top_reasons} for p in rows]
