"""Ranked risk table endpoint (plan day 12)."""

from flask import Blueprint, jsonify, request

from app.services.ranking_service import ranked_borrowers

bp = Blueprint("risk", __name__)


@bp.get("/ranked")
def ranked():
    """Latest scoring run, highest PD first. Query: limit (default 100), band (Low/Medium/High/Critical)."""
    limit = request.args.get("limit", default=100, type=int)
    return jsonify(ranked_borrowers(limit=max(1, min(limit, 1000)), band=request.args.get("band")))
