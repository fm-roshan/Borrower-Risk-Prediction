import os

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


class Config:
    SQLALCHEMY_DATABASE_URI = _database_url()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    MLFLOW_TRACKING_URI = os.getenv("MLFLOW_TRACKING_URI", "sqlite:///mlflow.db")
    CHAMPION_MODEL_NAME = os.getenv("CHAMPION_MODEL_NAME", "borrower-risk-pd3m")


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"


def get_config(name: str | None):
    return TestConfig if name == "test" else Config
