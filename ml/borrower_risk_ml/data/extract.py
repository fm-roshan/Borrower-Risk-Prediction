"""Extract borrower, rating, financial, spread and event data from PostgreSQL (plan days 1 and 3-4)."""

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from borrower_risk_ml.data.db import get_engine


def _read(sql: str, engine: Engine | None, date_cols: list[str]) -> pd.DataFrame:
    df = pd.read_sql(text(sql), engine or get_engine())
    for col in date_cols:
        df[col] = pd.to_datetime(df[col]).astype("datetime64[ns]")  # one resolution everywhere, so merge_asof keys match
    if df.empty:  # an empty result has no types: give id columns the integer type a filled one would have
        for col in df.columns:
            if col.endswith("_id"):
                df[col] = df[col].astype("int64")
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


def load_financial_statements(engine: Engine | None = None) -> pd.DataFrame:
    """Reported figures as stored (no ratios)."""
    return _read("SELECT * FROM financial_statements", engine, ["period_end_date", "available_date"])


def load_financials(engine: Engine | None = None) -> pd.DataFrame:
    """Financial ratios per borrower per quarter, derived from the reported figures (see features.ratios)."""
    from borrower_risk_ml.features import ratios

    return ratios.derive(load_financial_statements(engine))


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


def load_snapshots(engine: Engine | None = None) -> pd.DataFrame:
    df = _read(
        "SELECT id AS snapshot_id, borrower_id, as_of_date, is_active, default_3m, label_version FROM borrower_snapshots "
        "ORDER BY as_of_date, borrower_id",
        engine, ["as_of_date"],
    )
    df["is_active"] = df["is_active"].astype(bool)
    df["default_3m"] = df["default_3m"].astype("boolean")
    return df


def load_market_data(engine: Engine | None = None) -> pd.DataFrame:
    return _read("SELECT * FROM borrower_market_data", engine, ["as_of_date", "available_date"])


def load_instruments(engine: Engine | None = None) -> pd.DataFrame:
    df = _read(
        """SELECT id AS instrument_id, borrower_id, seniority, is_secured, issue_date, maturity_date, call_date, put_date
           FROM instruments""",
        engine, ["issue_date", "maturity_date", "call_date", "put_date"],
    )
    df["is_secured"] = df["is_secured"].fillna(False).astype(bool)
    return df


def load_sector_metrics(engine: Engine | None = None) -> pd.DataFrame:
    return _read("SELECT * FROM sector_metrics", engine, ["as_of_date", "available_date"])


def load_macro(engine: Engine | None = None) -> pd.DataFrame:
    return _read("SELECT * FROM macro_indicators", engine, ["as_of_date", "available_date"])
