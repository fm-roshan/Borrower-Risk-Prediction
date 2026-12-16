"""Borrower endpoints: list, and detail with latest prediction and history."""

from flask import Blueprint, jsonify

from app.db.models import Borrower, Prediction, Sector
from app.extensions import db
from app.services.portfolio_service import borrower_profile
from app.services.ranking_service import borrower_history, latest_run
from app.services.scoring_service import find_borrower

bp = Blueprint("borrowers", __name__)


@bp.get("")
def list_borrowers():
    rows = db.session.execute(
        db.select(Borrower, Sector.name).outerjoin(Sector, Sector.id == Borrower.sector_id).order_by(Borrower.borrower_code)
    ).all()
    return jsonify([{"borrower_code": b.borrower_code, "name": b.name, "sector": s, "is_lender": b.is_lender,
                     "status": b.status} for b, s in rows])


@bp.get("/<borrower_ref>")
def get_borrower(borrower_ref: str):
    b = find_borrower(borrower_ref)
    if b is None:
        return jsonify(error="borrower not found"), 404
    sector = db.session.get(Sector, b.sector_id).name if b.sector_id else None
    run = latest_run()
    latest = None
    if run is not None:
        p = db.session.execute(
            db.select(Prediction).where(Prediction.scoring_run_id == run.id, Prediction.borrower_id == b.id)
        ).scalars().first()
        if p:
            latest = {"scoring_run_id": p.scoring_run_id, "as_of_date": p.as_of_date.isoformat(), "pd_3m": p.pd_3m,
                      "risk_band": p.risk_band, "rank": p.risk_rank, "scorecard_score": p.scorecard_score,
                      "top_reasons": p.top_reasons, "model_version": p.model_version}
    return jsonify({"borrower_code": b.borrower_code, "name": b.name, "sector": sector, "is_lender": b.is_lender,
                    "status": b.status, "latest_prediction": latest, "history": borrower_history(b.id),
                    "profile": borrower_profile(b)})
