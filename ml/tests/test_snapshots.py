import pandas as pd
import pytest

from borrower_risk_ml.snapshots.point_in_time import as_of_join, assert_point_in_time, build_snapshot_grid


def test_grid_starts_at_first_month_end_after_data_is_available():
    borrowers = pd.DataFrame({"borrower_id": [1, 2]})
    first_available = pd.Series({1: pd.Timestamp("2024-02-14"), 2: pd.Timestamp("2024-03-31")})
    grid = build_snapshot_grid(borrowers, first_available, pd.Timestamp("2024-05-31"))
    assert grid[grid.borrower_id == 1]["as_of_date"].tolist() == list(pd.to_datetime(["2024-02-29", "2024-03-31", "2024-04-30", "2024-05-31"]))
    assert grid[grid.borrower_id == 2]["as_of_date"].min() == pd.Timestamp("2024-03-31")


def test_borrower_without_data_gets_no_snapshots():
    grid = build_snapshot_grid(pd.DataFrame({"borrower_id": [1, 9]}), pd.Series({1: pd.Timestamp("2024-02-14")}), pd.Timestamp("2024-03-31"))
    assert set(grid["borrower_id"]) == {1}


def _fin():
    return pd.DataFrame({
        "borrower_id": [1, 1],
        "period_end_date": pd.to_datetime(["2025-06-30", "2025-09-30"]),
        "available_date": pd.to_datetime(["2025-08-14", "2025-11-14"]),
        "debt_to_ebitda": [3.0, 6.0],
    })


def test_as_of_join_ignores_data_not_yet_available():
    snaps = pd.DataFrame({"borrower_id": [1, 1, 1], "as_of_date": pd.to_datetime(["2025-07-31", "2025-09-30", "2025-11-30"])})
    out = as_of_join(snaps, _fin())
    assert out["debt_to_ebitda"].isna().tolist() == [True, False, False]
    assert out["debt_to_ebitda"].tolist()[1:] == [3.0, 6.0]  # Q3 (6.0) only after 2025-11-14
    assert_point_in_time(out)


def test_as_of_join_keeps_order_and_does_not_mix_borrowers():
    snaps = pd.DataFrame({"borrower_id": [2, 1], "as_of_date": pd.to_datetime(["2025-12-31", "2025-12-31"])})
    out = as_of_join(snaps, _fin())
    assert out["borrower_id"].tolist() == [2, 1]
    assert out["debt_to_ebitda"].isna().tolist() == [True, False]


def test_poison_row_after_as_of_date_changes_nothing():
    snaps = pd.DataFrame({"borrower_id": [1], "as_of_date": pd.to_datetime(["2025-09-30"])})
    poisoned = pd.concat([_fin(), pd.DataFrame({
        "borrower_id": [1], "period_end_date": pd.to_datetime(["2025-12-31"]),
        "available_date": pd.to_datetime(["2026-02-14"]), "debt_to_ebitda": [999.0]})])
    assert as_of_join(snaps, poisoned)["debt_to_ebitda"].iloc[0] == 3.0


def test_assert_point_in_time_catches_leakage():
    bad = pd.DataFrame({"as_of_date": pd.to_datetime(["2025-01-31"]), "available_date": pd.to_datetime(["2025-02-14"])})
    with pytest.raises(AssertionError):
        assert_point_in_time(bad)
