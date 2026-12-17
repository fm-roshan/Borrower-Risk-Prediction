"""Pipeline endpoints (plan day 3): run the snapshot build, list runs, summarise snapshots."""

from flask import Blueprint, jsonify

from app.db.models import PipelineRun
from app.extensions import db
from app.services.pipeline_service import PipelineBusy, run_all, run_pipeline, run_snapshot_pipeline, run_to_dict, snapshot_summary

bp = Blueprint("pipeline", __name__)


@bp.post("/snapshots")
def run_snapshots():
    try:
        run = run_snapshot_pipeline()
    except PipelineBusy as exc:
        return jsonify(error=str(exc)), 409
    return jsonify(run_to_dict(run)), (201 if run.status == "done" else 500)


def _respond(name: str):
    try:
        run = run_pipeline(name)
    except PipelineBusy as exc:
        return jsonify(error=str(exc)), 409
    return jsonify(run_to_dict(run)), (201 if run.status == "done" else 500)


@bp.post("/features")
def run_features():
    """Build and store features + expert scorecard for every snapshot."""
    return _respond("features")


@bp.post("/train")
def run_train():
    """Train Logistic Regression, XGBoost, Random Forest, LightGBM and CatBoost, calibrate, compare, register the champion."""
    return _respond("train")


@bp.post("/score")
def run_score():
    return _respond("score")


@bp.post("/run-all")
def run_everything():
    """Snapshots, features, training, scoring in order. Stops at the first failure."""
    try:
        runs = run_all()
    except PipelineBusy as exc:
        return jsonify(error=str(exc)), 409
    ok = all(r.status == "done" for r in runs)
    return jsonify({"status": "done" if ok else "failed", "runs": [run_to_dict(r) for r in runs]}), (201 if ok else 500)


@bp.get("/runs")
def list_runs():
    runs = db.session.execute(db.select(PipelineRun).order_by(PipelineRun.id.desc()).limit(50)).scalars()
    return jsonify([run_to_dict(r) for r in runs])


@bp.get("/runs/<int:run_id>")
def get_run(run_id: int):
    run = db.session.get(PipelineRun, run_id)
    if run is None:
        return jsonify(error="run not found"), 404
    return jsonify(run_to_dict(run))


@bp.get("/snapshots/summary")
def summary():
    return jsonify(snapshot_summary())
