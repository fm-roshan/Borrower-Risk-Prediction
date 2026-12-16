"""Fund endpoints for the dashboard: list of funds with risk summary, and one fund's portfolio risk."""

from flask import Blueprint, jsonify

from app.services.portfolio_service import fund_portfolio, list_funds

bp = Blueprint("funds", __name__)


@bp.get("")
def funds():
    return jsonify(list_funds())


@bp.get("/<int:fund_id>")
def fund(fund_id: int):
    detail = fund_portfolio(fund_id)
    return (jsonify(detail), 200) if detail else (jsonify(error="fund not found"), 404)
