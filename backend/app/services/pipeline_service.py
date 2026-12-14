"""Run the snapshot + default_3m pipeline from the backend and record each run (plan day 3)."""

from datetime import UTC, datetime, timedelta

from borrower_risk_ml.pipelines import build_dataset, build_features, score, train
from borrower_risk_ml.snapshots.quality import DataQualityError

from app.db.models import PipelineRun
from app.extensions import db

STALE_AFTER = timedelta(minutes=15)  # a 'running' row older than this is treated as a crashed run
STEPS = ("snapshots", "features", "train", "score")


class PipelineBusy(Exception):
    """Another run of the same pipeline is still in progress."""


def _utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def _step(name: str):
    """The function that runs one pipeline step against the app database; returns a stats dict."""
    if name == "snapshots":
        return build_dataset.run
    if name == "features":
        return build_features.run
    if name == "train":
        return train.run
    if name == "score":
        return lambda engine: score.score_all(engine)
    raise ValueError(f"unknown pipeline step: {name}")


def run_pipeline(name: str) -> PipelineRun:
    """Run one step inline and return the finished PipelineRun (status done or failed)."""
    step = _step(name)
    cutoff = _utcnow() - STALE_AFTER
    busy = db.session.execute(
        db.select(PipelineRun).where(
            PipelineRun.pipeline == name, PipelineRun.status == "running", PipelineRun.started_at > cutoff
        )
    ).first()
    if busy:
        raise PipelineBusy(f"{name} pipeline is already running")

    run = PipelineRun(pipeline=name, status="running")
    db.session.add(run)
    db.session.commit()  # visible to other requests while the step runs

    try:
        stats = step(db.engine)
        run.status, run.stats, run.definition_version = "done", stats, stats.get("definition_version")
    except DataQualityError as exc:
        run.status, run.error = "failed", "Data quality check failed: " + "; ".join(exc.errors)
    except Exception as exc:  # noqa: BLE001 - record any failure on the run, then report it
        db.session.rollback()
        run = db.session.get(PipelineRun, run.id)
        run.status, run.error = "failed", f"{type(exc).__name__}: {exc}"
    run.finished_at = _utcnow()
    db.session.commit()
    return run


def run_snapshot_pipeline() -> PipelineRun:
    return run_pipeline("snapshots")


def run_all() -> list[PipelineRun]:
    """Snapshots, features, training, scoring in order; stops at the first failed step."""
    runs = []
    for name in STEPS:
        run = run_pipeline(name)
        runs.append(run)
        if run.status != "done":
            break
    return runs


def run_to_dict(run: PipelineRun) -> dict:
    return {
        "id": run.id,
        "pipeline": run.pipeline,
        "status": run.status,
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "finished_at": run.finished_at.isoformat() if run.finished_at else None,
        "definition_version": run.definition_version,
        "stats": run.stats,
        "error": run.error,
    }


def snapshot_summary() -> dict:
    """Counts straight from borrower_snapshots."""
    from app.db.models import BorrowerSnapshot as S

    def count(*conds):
        return db.session.scalar(db.select(db.func.count()).select_from(S).where(*conds))

    first, last = db.session.execute(db.select(db.func.min(S.as_of_date), db.func.max(S.as_of_date))).one()
    return {
        "total": count(),
        "borrowers": db.session.scalar(db.select(db.func.count(db.distinct(S.borrower_id)))),
        "active": count(S.is_active.is_(True)),
        "positive_active": count(S.is_active.is_(True), S.default_3m.is_(True)),
        "negative_active": count(S.is_active.is_(True), S.default_3m.is_(False)),
        "already_in_default": count(S.is_active.is_(False)),
        "unlabelled": count(S.default_3m.is_(None)),
        "first_as_of_date": first.isoformat() if first else None,
        "last_as_of_date": last.isoformat() if last else None,
    }
