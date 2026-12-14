"""Batch score-all for active borrowers and persist predictions (plan day 7)."""

from datetime import date

from borrower_risk_ml.pipelines import score

from app.extensions import db


def score_all(as_of_date: date | None = None) -> dict:
    """Score every active borrower with the champion model; returns the run summary."""
    return score.score_all(db.engine, as_of_date)
