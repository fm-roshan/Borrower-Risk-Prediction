"""ML / application tables: snapshots, features, scorecard, models, scoring runs, predictions."""

from app.db.models._base import created_at
from app.extensions import db


class BorrowerSnapshot(db.Model):
    """One row per borrower per observation date, with the default_3m label."""

    __tablename__ = "borrower_snapshots"
    id = db.Column(db.Integer, primary_key=True)
    borrower_id = db.Column(db.Integer, db.ForeignKey("borrowers.id"), nullable=False, index=True)
    as_of_date = db.Column(db.Date, nullable=False, index=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    default_3m = db.Column(db.Boolean)  # null until labelled / horizon not yet elapsed
    default_3m_event_id = db.Column(db.Integer, db.ForeignKey("default_events.id"))
    label_version = db.Column(db.String(16))
    created_at = created_at()
    __table_args__ = (db.UniqueConstraint("borrower_id", "as_of_date"),)


class FeatureValue(db.Model):
    __tablename__ = "feature_values"
    id = db.Column(db.Integer, primary_key=True)
    snapshot_id = db.Column(db.Integer, db.ForeignKey("borrower_snapshots.id"), nullable=False)
    feature_version = db.Column(db.String(32), nullable=False)
    features = db.Column(db.JSON, nullable=False)  # {feature_name: value}
    created_at = created_at()
    __table_args__ = (db.UniqueConstraint("snapshot_id", "feature_version"),)


class ScorecardResult(db.Model):
    __tablename__ = "scorecard_results"
    id = db.Column(db.Integer, primary_key=True)
    snapshot_id = db.Column(db.Integer, db.ForeignKey("borrower_snapshots.id"), nullable=False)
    scorecard_version = db.Column(db.String(32), nullable=False)
    total_score = db.Column(db.Float, nullable=False)
    risk_band = db.Column(db.String(16))
    factor_scores = db.Column(db.JSON)  # {factor_code: points}
    created_at = created_at()
    __table_args__ = (db.UniqueConstraint("snapshot_id", "scorecard_version"),)


class ModelVersion(db.Model):
    __tablename__ = "model_versions"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), nullable=False)
    version = db.Column(db.String(32), nullable=False)
    algorithm = db.Column(db.String(64))  # logistic / xgboost / random_forest / lightgbm / catboost
    mlflow_run_id = db.Column(db.String(64))
    feature_version = db.Column(db.String(32))
    calibration_method = db.Column(db.String(32))  # isotonic / sigmoid / none
    threshold = db.Column(db.Float)
    artifact_path = db.Column(db.String(512))  # saved model bundle (joblib), relative to the project root
    is_champion = db.Column(db.Boolean, default=False, nullable=False)
    metrics = db.Column(db.JSON)
    created_at = created_at()
    __table_args__ = (db.UniqueConstraint("name", "version"),)


class ScoringRun(db.Model):
    __tablename__ = "scoring_runs"
    id = db.Column(db.Integer, primary_key=True)
    model_version_id = db.Column(db.Integer, db.ForeignKey("model_versions.id"), nullable=False)
    as_of_date = db.Column(db.Date, nullable=False)
    feature_version = db.Column(db.String(32))
    status = db.Column(db.String(16), default="pending", nullable=False)  # pending / running / done / failed
    borrower_count = db.Column(db.Integer)
    started_at = created_at()
    finished_at = db.Column(db.DateTime)


class Prediction(db.Model):
    __tablename__ = "predictions"
    id = db.Column(db.Integer, primary_key=True)
    scoring_run_id = db.Column(db.Integer, db.ForeignKey("scoring_runs.id"), nullable=False)
    snapshot_id = db.Column(db.Integer, db.ForeignKey("borrower_snapshots.id"))
    borrower_id = db.Column(db.Integer, db.ForeignKey("borrowers.id"), nullable=False, index=True)
    as_of_date = db.Column(db.Date, nullable=False)
    pd_3m = db.Column(db.Float, nullable=False)
    scorecard_score = db.Column(db.Float)
    risk_band = db.Column(db.String(16))
    risk_rank = db.Column(db.Integer)
    top_reasons = db.Column(db.JSON)  # [{"feature", "value", "shap", "text"}] x3
    model_version = db.Column(db.String(32), nullable=False)
    feature_version = db.Column(db.String(32), nullable=False)
    created_at = created_at()
    __table_args__ = (db.UniqueConstraint("scoring_run_id", "borrower_id"),)


class PipelineRun(db.Model):
    """One execution of a data pipeline (e.g. the snapshot + label build)."""

    __tablename__ = "pipeline_runs"
    id = db.Column(db.Integer, primary_key=True)
    pipeline = db.Column(db.String(64), nullable=False, index=True)  # snapshots
    status = db.Column(db.String(16), default="running", nullable=False)  # running / done / failed
    started_at = created_at()
    finished_at = db.Column(db.DateTime)
    definition_version = db.Column(db.String(16))
    stats = db.Column(db.JSON)  # summary returned by the pipeline
    error = db.Column(db.Text)
