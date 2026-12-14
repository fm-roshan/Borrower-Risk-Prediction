"""Model registry endpoints: all trained models and the champion."""

from flask import Blueprint, jsonify

from app.services.champion_model import get_champion, list_models

bp = Blueprint("models", __name__)


@bp.get("")
def models():
    return jsonify(list_models())


@bp.get("/champion")
def champion():
    c = get_champion()
    return (jsonify(c), 200) if c else (jsonify(error="no champion model: run the training pipeline first"), 404)
