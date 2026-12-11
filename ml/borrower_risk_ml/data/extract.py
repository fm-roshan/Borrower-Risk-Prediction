"""Extract borrower, rating, financial, spread and event data from PostgreSQL (plan days 1 and 3-4)."""

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from borrower_risk_ml.data.db import get_engine


def _read(sql: str, engine: Engine | None, date_cols: list[str]) -> pd.DataFrame:
    df = pd.read_sql(text(sql), engine or get_engine())
    for col in date_cols:
        df[col] = pd.to_datetime(df[col])
    return df


def load_borrowers(engine: Engine | None = None) -> pd.DataFrame:
    return _read(
        "SELECT id AS borrower_id, borrower_code, name, sector_id, issuer_group_id, is_lender, status FROM borrowers",
        engine, [],
    )


def load_ratings(engine: Engine | None = None) -> pd.DataFrame:
    return _read(
        """SELECT id AS rating_id, borrower_id, instrument_id, agency, rating, rating_notch, outlook, watch,
                  action_type, action_date, available_date, rationale_tone_score
           FROM credit_ratings""",
        engine, ["action_date", "available_date"],
    )


def load_financials(engine: Engine | None = None) -> pd.DataFrame:
    return _read("SELECT * FROM borrower_financials", engine, ["period_end_date", "available_date"])


def load_spreads(engine: Engine | None = None) -> pd.DataFrame:
    return _read(
        """SELECT i.borrower_id, m.* FROM instrument_market_data m
           JOIN instruments i ON i.id = m.instrument_id""",
        engine, ["as_of_date", "available_date"],
    )


def load_borrower_events(engine: Engine | None = None) -> pd.DataFrame:
    return _read(
        """SELECT id AS event_id, borrower_id, event_type, event_date, available_date, days_late, severity
           FROM borrower_events""",
        engine, ["event_date", "available_date"],
    )


def load_default_events(engine: Engine | None = None) -> pd.DataFrame:
    """The recorded (approved) defaults in the default_events table."""
    return _read(
        """SELECT id AS default_event_id, borrower_id, default_type, default_date, available_date,
                  reconciliation_status, is_approved, definition_version
           FROM default_events""",
        engine, ["default_date", "available_date"],
    )
