"""MLflow experiment tracking (plan day 8). Tracking is best effort: a tracking failure never fails training."""

from contextlib import contextmanager
from pathlib import Path

from borrower_risk_ml.config import MLFLOW_EXPERIMENT_NAME, MLFLOW_TRACKING_URI, PROJECT_ROOT


def tracking_uri() -> str:
    """Relative sqlite:///name.db paths resolve against the project root, wherever the code runs from."""
    uri = MLFLOW_TRACKING_URI
    if uri.startswith("sqlite:///") and not uri.startswith("sqlite:////"):
        uri = "sqlite:///" + str((PROJECT_ROOT / uri[len("sqlite:///"):]).resolve())
    return uri


def init_tracking(experiment: str = MLFLOW_EXPERIMENT_NAME):
    import mlflow

    mlflow.set_tracking_uri(tracking_uri())
    mlflow.set_experiment(experiment)
    return mlflow


class RunLog:
    """What one tracked run recorded: its id, or the reason tracking was skipped."""

    def __init__(self):
        self.run_id: str | None = None
        self.error: str | None = None
        self._mlflow = None

    def params(self, values: dict):
        self._try(lambda m: m.log_params({k: str(v)[:250] for k, v in values.items()}))

    def metrics(self, values: dict, prefix: str = ""):
        flat = {f"{prefix}{k}": float(v) for k, v in values.items() if isinstance(v, (int, float)) and v is not None}
        self._try(lambda m: m.log_metrics(flat))

    def artifact(self, path: Path):
        self._try(lambda m: m.log_artifact(str(path)))

    def _try(self, fn):
        if self._mlflow is None:
            return
        try:
            fn(self._mlflow)
        except Exception as exc:  # noqa: BLE001
            self.error = f"{type(exc).__name__}: {exc}"


@contextmanager
def tracked_run(name: str, enabled: bool = True):
    log = RunLog()
    if not enabled:
        yield log
        return
    try:
        mlflow = init_tracking()
        run = mlflow.start_run(run_name=name)
        log._mlflow, log.run_id = mlflow, run.info.run_id
    except Exception as exc:  # noqa: BLE001
        log.error = f"{type(exc).__name__}: {exc}"
        yield log
        return
    try:
        yield log
    finally:
        try:
            mlflow.end_run()
        except Exception:  # noqa: BLE001
            pass
