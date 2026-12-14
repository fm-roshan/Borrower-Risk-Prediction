import pandas as pd

from borrower_risk_ml.snapshots.point_in_time import build_snapshot_grid
from borrower_risk_ml.snapshots.quality import check_snapshots


def _fin():
    return pd.DataFrame({
        "borrower_id": [1],
        "period_end_date": pd.to_datetime(["2025-12-31"]),
        "available_date": pd.to_datetime(["2025-02-14"]),  # first data known mid-Feb
    })


def _snaps(dates, labels):
    return pd.DataFrame({
        "borrower_id": 1,
        "as_of_date": pd.to_datetime(dates),
        "default_3m": pd.array(labels, dtype="boolean"),
    })


def test_clean_snapshots_have_no_errors():
    errors, warnings = check_snapshots(_snaps(["2025-02-28", "2025-03-31"], [True, False]), _fin())
    assert errors == [] and warnings == []


def test_empty_snapshots_are_an_error():
    errors, _ = check_snapshots(_snaps([], []), _fin())
    assert "no snapshots" in errors[0]


def test_duplicates_are_an_error():
    errors, _ = check_snapshots(_snaps(["2025-02-28", "2025-02-28"], [True, False]), _fin())
    assert any("duplicate" in e for e in errors)


def test_snapshot_before_first_available_data_is_an_error():
    errors, _ = check_snapshots(_snaps(["2025-01-31"], [False]), _fin())
    assert any("earlier than" in e for e in errors)


def test_no_positives_is_a_warning_not_an_error():
    errors, warnings = check_snapshots(_snaps(["2025-02-28"], [False]), _fin())
    assert errors == [] and any("no positive" in w for w in warnings)


def test_unlabelled_with_fully_observed_window_is_a_warning():
    _, warnings = check_snapshots(_snaps(["2025-02-28", "2025-03-31"], [True, pd.NA]), _fin())
    assert any("unlabelled" in w for w in warnings)


def test_empty_borrowers_grid_is_an_empty_frame():
    grid = build_snapshot_grid(pd.DataFrame({"borrower_id": []}), pd.Series(dtype="datetime64[ns]"), pd.Timestamp("2025-12-31"))
    assert grid.empty and list(grid.columns) == ["borrower_id", "as_of_date"]
