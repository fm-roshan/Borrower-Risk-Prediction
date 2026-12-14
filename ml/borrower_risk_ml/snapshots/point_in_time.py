"""Point-in-time borrower snapshots: only data available on the observation date (plan day 3)."""

import pandas as pd


def build_snapshot_grid(
    borrowers: pd.DataFrame,
    first_available: pd.Series,
    end: pd.Timestamp,
    freq: str = "ME",
) -> pd.DataFrame:
    """One row per (borrower_id, as_of_date) on each period end from the borrower's first usable date to `end`.

    first_available: borrower_id -> earliest available_date of any financials. A borrower gets its first
    snapshot on the first period end on or after that date, so every snapshot has at least some data.
    """
    rows = []
    for borrower_id in borrowers["borrower_id"]:
        if borrower_id not in first_available.index:
            continue
        dates = pd.date_range(first_available[borrower_id], end, freq=freq)
        rows.append(pd.DataFrame({"borrower_id": borrower_id, "as_of_date": dates}))
    if not rows:
        return pd.DataFrame({"borrower_id": pd.Series(dtype="int64"), "as_of_date": pd.Series(dtype="datetime64[ns]")})
    return pd.concat(rows, ignore_index=True)


def as_of_join(
    snapshots: pd.DataFrame, source: pd.DataFrame, date_col: str = "available_date", by: str | None = "borrower_id"
) -> pd.DataFrame:
    """Attach, to each snapshot, the latest source row with date_col <= as_of_date (no look-ahead).

    Snapshots with no such row get empty source columns. Row order and index of `snapshots` are kept.
    """
    left = snapshots.reset_index().sort_values("as_of_date")
    left["as_of_date"] = left["as_of_date"].astype("datetime64[ns]")
    right = source.sort_values(date_col).copy()
    right[date_col] = right[date_col].astype("datetime64[ns]")
    joined = pd.merge_asof(
        left, right, left_on="as_of_date", right_on=date_col, by=by, direction="backward", allow_exact_matches=True
    )
    return joined.sort_values("index").set_index("index").rename_axis(snapshots.index.name)


def assert_point_in_time(joined: pd.DataFrame, date_col: str = "available_date") -> None:
    """Raise if any joined row uses information dated after the snapshot's as_of_date."""
    bad = joined[date_col].notna() & (joined[date_col] > joined["as_of_date"])
    if bad.any():
        raise AssertionError(f"{int(bad.sum())} rows use {date_col} later than as_of_date")
