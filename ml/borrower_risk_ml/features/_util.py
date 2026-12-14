"""Shared helpers for the feature groups."""

import numpy as np
import pandas as pd

from borrower_risk_ml.snapshots.point_in_time import as_of_join


def asof(sn: pd.DataFrame, src: pd.DataFrame, cols: list[str], by: str | None = "borrower_id",
         date_col: str = "available_date") -> pd.DataFrame:
    """For each row of `sn` (RangeIndex), the latest `src` row with date_col <= as_of_date, as float columns."""
    left = sn[([by] if by else []) + ["as_of_date"]]
    joined = as_of_join(left, src[([by] if by else []) + [date_col] + cols], date_col=date_col, by=by)
    return joined[cols].reset_index(drop=True)


def to_float(s: pd.Series) -> pd.Series:
    """Booleans / nullable booleans / objects to float with NaN for missing."""
    return pd.to_numeric(s.astype("object").where(s.notna(), np.nan), errors="coerce").astype(float)


def windowed(sn: pd.DataFrame, events: pd.DataFrame, event_date_col: str, avail_col: str, days: int) -> pd.DataFrame:
    """Event rows joined to snapshots, kept when known by as_of_date and inside the trailing window.

    Returns the matching event rows with a `row` column = position of the snapshot in `sn`.
    """
    m = sn[["borrower_id", "as_of_date"]].reset_index().rename(columns={"index": "row"}).merge(
        events, on="borrower_id", how="inner"
    )
    keep = (m[avail_col] <= m["as_of_date"]) & (m[event_date_col] <= m["as_of_date"]) & (
        m[event_date_col] > m["as_of_date"] - pd.Timedelta(days=days)
    )
    return m[keep]
