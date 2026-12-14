"""Core definitions of the tables the ML pipelines write (they mirror the backend models, without importing them)."""

import sqlalchemy as sa

metadata = sa.MetaData()

feature_values = sa.Table(
    "feature_values", metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("snapshot_id", sa.Integer), sa.Column("feature_version", sa.String),
    sa.Column("features", sa.JSON), sa.Column("created_at", sa.DateTime),
)
scorecard_results = sa.Table(
    "scorecard_results", metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("snapshot_id", sa.Integer), sa.Column("scorecard_version", sa.String),
    sa.Column("total_score", sa.Float), sa.Column("risk_band", sa.String),
    sa.Column("factor_scores", sa.JSON), sa.Column("created_at", sa.DateTime),
)
model_versions = sa.Table(
    "model_versions", metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("name", sa.String), sa.Column("version", sa.String), sa.Column("algorithm", sa.String),
    sa.Column("mlflow_run_id", sa.String), sa.Column("feature_version", sa.String),
    sa.Column("calibration_method", sa.String), sa.Column("threshold", sa.Float),
    sa.Column("is_champion", sa.Boolean), sa.Column("metrics", sa.JSON), sa.Column("artifact_path", sa.String),
    sa.Column("created_at", sa.DateTime),
)
scoring_runs = sa.Table(
    "scoring_runs", metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("model_version_id", sa.Integer), sa.Column("as_of_date", sa.Date), sa.Column("feature_version", sa.String),
    sa.Column("status", sa.String), sa.Column("borrower_count", sa.Integer),
    sa.Column("started_at", sa.DateTime), sa.Column("finished_at", sa.DateTime),
)
predictions = sa.Table(
    "predictions", metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("scoring_run_id", sa.Integer), sa.Column("snapshot_id", sa.Integer), sa.Column("borrower_id", sa.Integer),
    sa.Column("as_of_date", sa.Date), sa.Column("pd_3m", sa.Float), sa.Column("scorecard_score", sa.Float),
    sa.Column("risk_band", sa.String), sa.Column("risk_rank", sa.Integer), sa.Column("top_reasons", sa.JSON),
    sa.Column("model_version", sa.String), sa.Column("feature_version", sa.String), sa.Column("created_at", sa.DateTime),
)


def utcnow():
    from datetime import UTC, datetime
    return datetime.now(UTC).replace(tzinfo=None)


def bulk_insert(conn, table: sa.Table, rows: list[dict], chunk: int = 1000) -> None:
    for i in range(0, len(rows), chunk):
        conn.execute(table.insert(), rows[i : i + chunk])
