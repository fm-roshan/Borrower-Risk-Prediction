
import pandas as pd
import pytest

from borrower_risk_ml.features.financial import build


def test_build_selects_latest_available_financial_record():
    snapshots = pd.DataFrame({
        "borrower_id": [1, 1],
        "as_of_date": pd.to_datetime(["2025-09-30", "2025-11-30"]),
    })

    financials = pd.DataFrame({
        "borrower_id": [1, 1],
        "available_date": pd.to_datetime(["2025-08-14", "2025-11-14"]),
        "debt_to_ebitda": [3.0, 6.0],
        "interest_coverage": [2.5, 1.5],
    })

    result = build(snapshots, financials=financials)

    assert result["debt_to_ebitda"].tolist() == [3.0, 6.0]
    assert result["interest_coverage"].tolist() == [2.5, 1.5]



def test_build_does_not_use_future_financial_records():
    snapshots = pd.DataFrame({
        "borrower_id": [1],
        "as_of_date": pd.to_datetime(["2025-09-30"]),
    })

    financials = pd.DataFrame({
        "borrower_id": [1, 1],
        "available_date": pd.to_datetime(["2025-08-14", "2025-11-14"]),
        "debt_to_ebitda": [3.0, 999.0],
    })

    result = build(snapshots, financials=financials)

    assert result["debt_to_ebitda"].iloc[0] == 3.0



def test_build_returns_missing_values_when_no_financial_record_is_available():
    snapshots = pd.DataFrame({
        "borrower_id": [1],
        "as_of_date": pd.to_datetime(["2025-07-31"]),
    })

    financials = pd.DataFrame({
        "borrower_id": [1],
        "available_date": pd.to_datetime(["2025-08-14"]),
        "debt_to_ebitda": [3.0],
    })

    result = build(snapshots, financials=financials)

    assert pd.isna(result["debt_to_ebitda"].iloc[0])


def test_build_requires_financial_records():
    snapshots = pd.DataFrame({
        "borrower_id": [1],
        "as_of_date": pd.to_datetime(["2025-09-30"]),
    })

    with pytest.raises(ValueError, match="Financial records must be provided"):
        build(snapshots)
