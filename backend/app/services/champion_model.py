"""Registered models and the current champion."""

from app.db.models import ModelVersion
from app.extensions import db


def model_to_dict(m: ModelVersion) -> dict:
    metrics = m.metrics or {}
    return {
        "id": m.id, "name": m.name, "version": m.version, "label": f"{m.name}-v{m.version}", "algorithm": m.algorithm,
        "feature_version": m.feature_version, "calibration_method": m.calibration_method, "is_champion": m.is_champion,
        "mlflow_run_id": m.mlflow_run_id, "created_at": m.created_at.isoformat() if m.created_at else None,
        "valid_metrics": metrics.get("valid"), "test_metrics": metrics.get("test"),
        "scorecard_baseline": metrics.get("scorecard_baseline"),
    }


def list_models() -> list[dict]:
    rows = db.session.execute(db.select(ModelVersion).order_by(ModelVersion.id.desc())).scalars()
    return [model_to_dict(m) for m in rows]


def get_champion() -> dict | None:
    m = db.session.execute(
        db.select(ModelVersion).where(ModelVersion.is_champion.is_(True)).order_by(ModelVersion.id.desc())
    ).scalars().first()
    return model_to_dict(m) if m else None
