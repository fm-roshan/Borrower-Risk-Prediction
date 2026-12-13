
import pandas as pd
import pytest

from borrower_risk_ml.features.trend import build


def test_build_calculates_financial_trends():
    snapshots = pd.DataFrame({
        "borrower_id": [1],
        "as_of_date": pd.to_datetime(["2025-06-30"]),
    })

    financials = pd.DataFrame({
        "borrower_id": [1, 1, 1],
        "period_end_date": pd.to_datetime([
            "2024-12-31",
            "2025-03-31",
            "2025-06-30",
        ]),
        "available_date": pd.to_datetime([
            "2025-02-14",
            "2025-05-15",
            "2025-06-30",
        ]),
        "debt_to_ebitda": [3.0, 4.0, 5.0],
        "interest_coverage": [3.0, 2.5, 2.0],
        "revenue_growth_yoy_pct": [5.0, 7.0, 10.0],
        "ebitda_margin_pct": [20.0, 22.0, 25.0],
    })

    result = build(snapshots, financials=financials)

    # 3-month trend
    assert result["debt_to_ebitda_change_3m"].iloc[0] == 2.0
    assert result["interest_coverage_change_3m"].iloc[0] == -1.0
    assert result["revenue_growth_yoy_pct_change_3m"].iloc[0] == 5.0
    assert result["ebitda_margin_pct_change_3m"].iloc[0] == 5.0

    # 6-month trend
    assert pd.isna(result["debt_to_ebitda_change_6m"].iloc[0])
    assert pd.isna(result["interest_coverage_change_6m"].iloc[0])


def test_build_does_not_use_future_financial_records():
    snapshots = pd.DataFrame({
        "borrower_id": [1],
        "as_of_date": pd.to_datetime(["2025-06-30"]),
    })

    financials = pd.DataFrame({
        "borrower_id": [1, 1],
        "period_end_date": pd.to_datetime([
            "2025-03-31",
            "2025-09-30",
        ]),
        "available_date": pd.to_datetime([
            "2025-05-15",
            "2025-11-14",
        ]),
        "debt_to_ebitda": [4.0, 999.0],
        "interest_coverage": [2.5, 999.0],
        "revenue_growth_yoy_pct": [7.0, 999.0],
        "ebitda_margin_pct": [22.0, 999.0],
    })

    result = build(snapshots, financials=financials)

    assert pd.isna(result["debt_to_ebitda_change_3m"].iloc[0])
    assert pd.isna(result["debt_to_ebitda_change_6m"].iloc[0])


def test_build_does_not_use_late_published_historical_records():
    snapshots = pd.DataFrame({
        "borrower_id": [1],
        "as_of_date": pd.to_datetime(["2025-06-30"]),
    })

    financials = pd.DataFrame({
        "borrower_id": [1, 1, 1],
        "period_end_date": pd.to_datetime([
            "2024-12-31",
            "2025-03-31",
            "2025-06-30",
        ]),
        "available_date": pd.to_datetime([
            "2025-02-14",
            "2025-06-15",
            "2025-06-30",
        ]),
        "debt_to_ebitda": [3.0, 4.0, 5.0],
        "interest_coverage": [3.0, 2.5, 2.0],
        "revenue_growth_yoy_pct": [5.0, 7.0, 10.0],
        "ebitda_margin_pct": [20.0, 22.0, 25.0],
    })

    result = build(snapshots, financials=financials)

    # The March record was not available by the March comparison date.
    assert result["debt_to_ebitda_change_3m"].iloc[0] == 2.0


def test_build_returns_missing_trends_without_historical_records():
    snapshots = pd.DataFrame({
        "borrower_id": [1],
        "as_of_date": pd.to_datetime(["2025-06-30"]),
    })

    financials = pd.DataFrame({
        "borrower_id": [1],
        "period_end_date": pd.to_datetime(["2025-06-30"]),
        "available_date": pd.to_datetime(["2025-06-30"]),
        "debt_to_ebitda": [5.0],
        "interest_coverage": [2.0],
        "revenue_growth_yoy_pct": [10.0],
        "ebitda_margin_pct": [25.0],
    })

    result = build(snapshots, financials=financials)

    assert pd.isna(result["debt_to_ebitda_change_3m"].iloc[0])
    assert pd.isna(result["debt_to_ebitda_change_6m"].iloc[0])


def test_build_requires_financial_records():
    snapshots = pd.DataFrame({
        "borrower_id": [1],
        "as_of_date": pd.to_datetime(["2025-06-30"]),
    })

    with pytest.raises(ValueError, match="Financial records must be provided"):
        build(snapshots)
