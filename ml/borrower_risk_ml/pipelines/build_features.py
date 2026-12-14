"""Build features and expert scores for every snapshot and store them (plan days 5-7).

Run:  python -m borrower_risk_ml.pipelines.build_features
Safe to re-run: rows of the same feature / scorecard version are replaced.
"""

import pandas as pd
import sqlalchemy as sa

from borrower_risk_ml.config import load_config
from borrower_risk_ml.data import extract
from borrower_risk_ml.data.db import get_engine
from borrower_risk_ml.data.tables import bulk_insert, feature_values, scorecard_results, utcnow
from borrower_risk_ml.features.build import FEATURE_VERSION, build_features
from borrower_risk_ml.features.leakage import verify_no_lookahead
from borrower_risk_ml.features.sources import load_sources
from borrower_risk_ml.scorecard.expert_scorecard import score


def load_weights(engine) -> dict[str, float]:
    with engine.connect() as conn:
        weights = {code: float(w) for code, w in conn.execute(sa.text("SELECT code, weight FROM factor_definitions"))}
    if not weights:
        raise LookupError("factor_definitions is empty: the scorecard needs the factor catalog (alembic upgrade head)")
    return weights


def _json_rows(frame: pd.DataFrame) -> list[dict]:
    clean = frame.astype(object).where(frame.notna(), None)
    return clean.to_dict("records")


def run(engine=None, features_config: dict | None = None, scorecard_config: dict | None = None) -> dict:
    engine = engine or get_engine()
    fcfg = features_config or load_config("features")
    scfg = scorecard_config or load_config("scorecard")
    version = fcfg["feature_version"]
    if version != FEATURE_VERSION:
        raise ValueError(f"configs/features.yaml says {version} but the code builds {FEATURE_VERSION}: bump both together")

    snapshots = extract.load_snapshots(engine)
    sources = load_sources(engine)
    X = build_features(snapshots, sources, fcfg["windows"])

    mismatches = verify_no_lookahead(X, snapshots, sources, sample=fcfg["leakage_check_sample"], windows=fcfg["windows"])
    if mismatches:
        raise AssertionError(f"leakage check failed, {len(mismatches)} values changed when future data was removed: {mismatches[:3]}")

    scores = score(X, load_weights(engine), scfg)
    now = utcnow()
    with engine.begin() as conn:
        conn.execute(feature_values.delete().where(feature_values.c.feature_version == version))
        bulk_insert(conn, feature_values, [
            {"snapshot_id": int(sid), "feature_version": version, "features": feats, "created_at": now}
            for sid, feats in zip(X.index, _json_rows(X))
        ])
        conn.execute(scorecard_results.delete().where(scorecard_results.c.scorecard_version == scfg["version"]))
        bulk_insert(conn, scorecard_results, [
            {"snapshot_id": int(sid), "scorecard_version": scfg["version"], "total_score": None if pd.isna(r.total_score) else float(r.total_score),
             "risk_band": r.risk_band if pd.notna(r.risk_band) else None, "factor_scores": r.factor_scores, "created_at": now}
            for sid, r in scores.iterrows()
        ])
    return {
        "feature_version": version,
        "scorecard_version": scfg["version"],
        "snapshots": int(len(X)),
        "features": int(X.shape[1]),
        "leakage_check": {"sampled": min(fcfg["leakage_check_sample"], len(X)), "mismatches": 0},
        "scorecard_bands": {k: int(v) for k, v in scores["risk_band"].value_counts().items()},
    }


def main() -> None:
    print(run())


if __name__ == "__main__":
    main()
