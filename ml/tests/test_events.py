
import pandas as pd
import pytest

from borrower_risk_ml.features.events import build


def test_build_calculates_event_counts():
    snapshots = pd.DataFrame({
        "borrower_id": [1],
        "as_of_date": pd.to_datetime(["2025-06-30"]),
    })

    events = pd.DataFrame({
        "borrower_id": [1, 1, 1, 1],
        "event_type": [
            "legal_case",
            "delayed_filing",
            "cfo_exit",
            "payment_default",
        ],
        "available_date": pd.to_datetime([
            "2025-01-10",
            "2025-04-10",
            "2025-05-10",
            "2025-05-15",
        ]),
        "severity": ["high", "medium", "medium", "high"],
        "days_late": [None, 30, None, None],
    })

    result = build(snapshots, events=events)

    assert result["event_count_3m"].iloc[0] == 2
    assert result["event_count_12m"].iloc[0] == 3
    assert result["high_severity_event_count_12m"].iloc[0] == 1
    assert result["legal_case_count_12m"].iloc[0] == 1
    assert result["delayed_filing_count_12m"].iloc[0] == 1
    assert result["management_exit_count_12m"].iloc[0] == 1
    assert result["max_days_late_12m"].iloc[0] == 30


def test_build_does_not_use_future_events():
    snapshots = pd.DataFrame({
        "borrower_id": [1],
        "as_of_date": pd.to_datetime(["2025-06-30"]),
    })

    events = pd.DataFrame({
        "borrower_id": [1, 1],
        "event_type": ["legal_case", "legal_case"],
        "available_date": pd.to_datetime([
            "2025-05-10",
            "2025-08-10",
        ]),
        "severity": ["high", "high"],
        "days_late": [None, None],
    })

    result = build(snapshots, events=events)

    assert result["event_count_12m"].iloc[0] == 1


def test_build_excludes_default_related_events():
    snapshots = pd.DataFrame({
        "borrower_id": [1],
        "as_of_date": pd.to_datetime(["2025-06-30"]),
    })

    events = pd.DataFrame({
        "borrower_id": [1, 1],
        "event_type": ["payment_default", "insolvency_filing"],
        "available_date": pd.to_datetime([
            "2025-05-10",
            "2025-05-15",
        ]),
        "severity": ["high", "high"],
        "days_late": [None, None],
    })

    result = build(snapshots, events=events)

    assert result["event_count_12m"].iloc[0] == 0


def test_build_returns_zero_counts_when_no_events_are_available():
    snapshots = pd.DataFrame({
        "borrower_id": [1],
        "as_of_date": pd.to_datetime(["2025-01-31"]),
    })

    events = pd.DataFrame({
        "borrower_id": [1],
        "event_type": ["legal_case"],
        "available_date": pd.to_datetime(["2025-03-10"]),
        "severity": ["high"],
        "days_late": [None],
    })

    result = build(snapshots, events=events)

    assert result["event_count_3m"].iloc[0] == 0
    assert result["event_count_12m"].iloc[0] == 0
    assert pd.isna(result["max_days_late_12m"].iloc[0])


def test_build_requires_event_records():
    snapshots = pd.DataFrame({
        "borrower_id": [1],
        "as_of_date": pd.to_datetime(["2025-06-30"]),
    })

    with pytest.raises(ValueError, match="Event records must be provided"):
        build(snapshots)
