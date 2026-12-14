"""Scoring endpoints (plan days 9-11): score one borrower, trigger score-all."""

from datetime import date

from borrower_risk_ml.pipelines.score import NoChampionError
from flask import Blueprint, jsonify, request

from app.services import batch_scoring, scoring_service

bp = Blueprint("scoring", __name__)


def _as_of(body: dict):
    return date.fromisoformat(body["as_of_date"]) if body.get("as_of_date") else None


@bp.post("/score")
def score_one():
    """Body: {"borrower": "B001", "as_of_date": "2026-03-31" (optional)}. Scores now; nothing is stored."""
    body = request.get_json(silent=True) or {}
    ref = body.get("borrower") or body.get("borrower_code")
    if not ref:
        return jsonify(error="send {'borrower': '<borrower code>'}"), 400
    borrower = scoring_service.find_borrower(str(ref))
    if borrower is None:
        return jsonify(error=f"borrower {ref} not found"), 404
    try:
        return jsonify(scoring_service.score_borrower(borrower, _as_of(body)))
    except ValueError as exc:
        return jsonify(error=f"bad as_of_date: {exc}"), 400
    except NoChampionError as exc:
        return jsonify(error=str(exc)), 409
    except LookupError as exc:
        return jsonify(error=str(exc)), 404


@bp.post("/score-all")
def score_all():
    """Score every active borrower with the champion model and store a versioned scoring run."""
    body = request.get_json(silent=True) or {}
    try:
        return jsonify(batch_scoring.score_all(_as_of(body))), 201
    except ValueError as exc:
        return jsonify(error=f"bad as_of_date: {exc}"), 400
    except NoChampionError as exc:
        return jsonify(error=str(exc)), 409
    except LookupError as exc:
        return jsonify(error=str(exc)), 404
