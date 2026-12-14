"""Score active borrowers with the champion model and store versioned predictions (plan days 9-12).

Run:  python -m borrower_risk_ml.pipelines.score
"""

import sys
from datetime import date

import pandas as pd
import sqlalchemy as sa

from borrower_risk_ml.config import PROJECT_ROOT, load_config
from borrower_risk_ml.data.db import get_engine
from borrower_risk_ml.data.tables import bulk_insert, model_versions, predictions, scoring_runs, utcnow
from borrower_risk_ml.explain.shap_reasons import top_reasons
from borrower_risk_ml.models.bundle import PDModel
from borrower_risk_ml.models.dataset import load_training_frame


class NoChampionError(LookupError):
    """No trained champion model is registered."""


def pd_band(pd_value: float, bands: list[dict]) -> str:
    """Highest band ({name, from}) whose lower bound the PD reaches."""
    ordered = sorted(bands, key=lambda b: b["from"])
    name = ordered[0]["name"]
    for b in ordered:
        if pd_value >= b["from"]:
            name = b["name"]
    return name


def load_champion(engine, root=PROJECT_ROOT) -> tuple[PDModel, int]:
    """The model flagged is_champion, and its model_versions id."""
    with engine.connect() as conn:
        row = conn.execute(
            sa.select(model_versions.c.id, model_versions.c.artifact_path)
            .where(model_versions.c.is_champion.is_(True)).order_by(model_versions.c.id.desc())
        ).first()
    if row is None or not row.artifact_path:
        raise NoChampionError("no champion model: run the training pipeline first")
    path = root / row.artifact_path
    if not path.exists():
        raise NoChampionError(f"champion artifact missing: {row.artifact_path}")
    return PDModel.load(path), row.id


def latest_snapshots(frame: pd.DataFrame, as_of_date=None) -> pd.DataFrame:
    """Each borrower's latest snapshot (on/before as_of_date), kept only if the borrower is not already in default."""
    df = frame if as_of_date is None else frame[frame["as_of_date"] <= pd.Timestamp(as_of_date)]
    latest = df.sort_values("as_of_date").groupby("borrower_id").tail(1)
    return latest[latest["is_active"]]


def score_frame(model: PDModel, frame: pd.DataFrame, labels: dict, bands: list[dict]) -> pd.DataFrame:
    """PD, band, rank and top reasons for each row of frame (needs the model's feature columns)."""
    out = frame[["borrower_id", "as_of_date", "scorecard_score", "scorecard_band"]].copy()
    out["pd_3m"] = model.predict_pd(frame)
    out["risk_band"] = [pd_band(p, bands) for p in out["pd_3m"]]
    out["top_reasons"] = top_reasons(model, frame, labels)
    out["risk_rank"] = out["pd_3m"].rank(method="first", ascending=False).astype(int)
    return out.sort_values("risk_rank")


def _prepare(engine, model: PDModel, as_of_date):
    cfg, fcfg, scard = load_config("training"), load_config("features"), load_config("scorecard")
    frame = load_training_frame(engine, model.feature_version, scard["version"])
    return latest_snapshots(frame, as_of_date), fcfg["labels"], cfg["pd_bands"]


def score_all(engine=None, as_of_date: date | None = None, root=PROJECT_ROOT) -> dict:
    """Score every active borrower; store one scoring_run and its predictions. Returns a summary."""
    engine = engine or get_engine()
    model, model_id = load_champion(engine, root)
    snaps, labels, bands = _prepare(engine, model, as_of_date)
    if snaps.empty:
        raise LookupError("no active snapshots to score")
    scored = score_frame(model, snaps, labels, bands)
    started = utcnow()
    with engine.begin() as conn:
        run_id = conn.execute(scoring_runs.insert().values(
            model_version_id=model_id, as_of_date=scored["as_of_date"].max().date(), feature_version=model.feature_version,
            status="done", borrower_count=len(scored), started_at=started, finished_at=utcnow())).inserted_primary_key[0]
        rows = [{
            "scoring_run_id": run_id, "snapshot_id": int(sid), "borrower_id": int(r.borrower_id),
            "as_of_date": r.as_of_date.date(), "pd_3m": float(r.pd_3m),
            "scorecard_score": None if pd.isna(r.scorecard_score) else float(r.scorecard_score),
            "risk_band": r.risk_band, "risk_rank": int(r.risk_rank), "top_reasons": r.top_reasons,
            "model_version": model.label, "feature_version": model.feature_version, "created_at": started,
        } for sid, r in scored.iterrows()]
        bulk_insert(conn, predictions, rows)
    return {"scoring_run_id": run_id, "model_version": model.label, "borrowers_scored": len(scored),
            "bands": scored["risk_band"].value_counts().to_dict()}


def score_borrower(engine, borrower_id: int, as_of_date: date | None = None, root=PROJECT_ROOT) -> dict:
    """Score one borrower's latest active snapshot (not stored). Raises LookupError if there is none."""
    model, _ = load_champion(engine, root)
    snaps, labels, bands = _prepare(engine, model, as_of_date)
    one = snaps[snaps["borrower_id"] == borrower_id]
    if one.empty:
        raise LookupError(f"no active snapshot for borrower {borrower_id}")
    r = score_frame(model, one, labels, bands).iloc[0]
    return {"borrower_id": borrower_id, "snapshot_id": int(one.index[0]), "as_of_date": r.as_of_date.date().isoformat(),
            "pd_3m": float(r.pd_3m), "risk_band": r.risk_band,
            "scorecard_score": None if pd.isna(r.scorecard_score) else float(r.scorecard_score),
            "scorecard_band": r.scorecard_band, "top_reasons": r.top_reasons, "model_version": model.label,
            "feature_version": model.feature_version}


def main() -> None:
    print(score_all())


if __name__ == "__main__":
    sys.exit(main())
