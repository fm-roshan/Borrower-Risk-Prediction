"""Load the modelling frame: snapshots + stored features + expert score."""

import json

import pandas as pd
import sqlalchemy as sa

from borrower_risk_ml.data import extract


def load_feature_frame(engine, feature_version: str) -> pd.DataFrame:
    """Stored features, one row per snapshot (index = snapshot_id), float columns."""
    with engine.connect() as conn:
        rows = conn.execute(
            sa.text("SELECT snapshot_id, features FROM feature_values WHERE feature_version = :v ORDER BY snapshot_id"),
            {"v": feature_version},
        ).all()
    if not rows:
        raise LookupError(f"no stored features for version {feature_version}: run the feature build first")
    feats = [json.loads(f) if isinstance(f, str) else f for _, f in rows]
    return pd.DataFrame(feats, index=pd.Index([r[0] for r in rows], name="snapshot_id")).astype(float)


def load_scorecard(engine, version: str) -> pd.DataFrame:
    with engine.connect() as conn:
        rows = conn.execute(
            sa.text("SELECT snapshot_id, total_score, risk_band FROM scorecard_results WHERE scorecard_version = :v"),
            {"v": version},
        ).all()
    return pd.DataFrame(rows, columns=["snapshot_id", "scorecard_score", "scorecard_band"]).set_index("snapshot_id")


def load_training_frame(engine, feature_version: str, scorecard_version: str) -> pd.DataFrame:
    """All snapshots with their features and scorecard score; index = snapshot_id."""
    snaps = extract.load_snapshots(engine).set_index("snapshot_id")
    return snaps.join(load_feature_frame(engine, feature_version), how="inner").join(
        load_scorecard(engine, scorecard_version), how="left"
    )
