"""Score one borrower: PD, band, scorecard and top reasons (plan day 9)."""

from datetime import date

from borrower_risk_ml.pipelines import score

from app.db.models import Borrower
from app.extensions import db


def find_borrower(ref: str) -> Borrower | None:
    """Look a borrower up by code (e.g. B001) or numeric id."""
    b = db.session.execute(db.select(Borrower).where(Borrower.borrower_code == ref)).scalars().first()
    if b is None and str(ref).isdigit():
        b = db.session.get(Borrower, int(ref))
    return b


def score_borrower(borrower: Borrower, as_of_date: date | None = None) -> dict:
    result = score.score_borrower(db.engine, borrower.id, as_of_date)
    return {**result, "borrower_code": borrower.borrower_code, "name": borrower.name}
