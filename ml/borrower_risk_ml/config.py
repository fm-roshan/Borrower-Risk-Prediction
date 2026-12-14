"""Settings and YAML config loading for the ML pipeline."""

import os
from pathlib import Path

import yaml
from dotenv import load_dotenv
from sqlalchemy import URL

load_dotenv()


def _database_url() -> str:
    """Build the PostgreSQL URL from DATABASE_* env vars (password is URL-escaped)."""
    return URL.create(
        "postgresql+psycopg2",
        username=os.getenv("DATABASE_USERNAME"),
        password=os.getenv("DATABASE_PASSWORD"),
        host=os.getenv("DATABASE_HOST_NAME", "localhost"),
        port=int(os.getenv("DATABASE_PORT", "5432")),
        database=os.getenv("DATABASE_NAME"),
    ).render_as_string(hide_password=False)

ML_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = ML_ROOT.parent
CONFIG_DIR = ML_ROOT / "configs"

DATABASE_URL = _database_url()
MLFLOW_TRACKING_URI = os.getenv("MLFLOW_TRACKING_URI", "sqlite:///mlflow.db")  # relative sqlite: paths resolve against PROJECT_ROOT
MLFLOW_EXPERIMENT_NAME = os.getenv("MLFLOW_EXPERIMENT_NAME", "borrower-risk-pd3m")

PREDICTION_HORIZON_MONTHS = 3


def load_config(name: str) -> dict:
    """Load configs/<name>.yaml."""
    with open(CONFIG_DIR / f"{name}.yaml") as fh:
        return yaml.safe_load(fh) or {}
