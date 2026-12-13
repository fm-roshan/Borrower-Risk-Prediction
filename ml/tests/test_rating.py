import pandas as pd
import pytest

from borrower_risk_ml.features.rating import build


def test_build_selects_latest_rating_from_multiple_agencies():
    snapshots = pd.DataFrame({
        "borrower_id": [1],
        "as_of_date": pd.to_datetime(["2025-06-30"]),
    })

    ratings = pd.DataFrame({
        "borrower_id": [1, 1, 1],
        "agency": ["AGENCY_A", "AGENCY_A", "AGENCY_B"],
        "rating_notch": [6, 7, 4],
        "outlook": ["stable", "negative", "stable"],
        "watch": [None, "watch_negative", None],
        "action_type": ["assigned", "downgrade", "assigned"],
        "action_date": pd.to_datetime([
            "2025-01-10", "2025-03-10", "2025-02-10"
        ]),
        "available_date": pd.to_datetime([
            "2025-01-10", "2025-03-10", "2025-02-10"
        ]),
        "rationale_tone_score": [0.1, -0.3, 0.5],
    })

    result = build(snapshots, ratings=ratings)

    assert result["current_rating_notch"].iloc[0] == 7
    assert result["rating_downgrade_count"].iloc[0] == 1
    assert result["rating_negative_outlook"].iloc[0] == 1
    assert result["rating_watch_negative"].iloc[0] == 1
    assert result["rating_action_count"].iloc[0] == 3
    assert result["rating_rationale_tone"].iloc[0] == pytest.approx(0.1)


def test_build_does_not_use_future_rating_records():
    snapshots = pd.DataFrame({
        "borrower_id": [1],
        "as_of_date": pd.to_datetime(["2025-06-30"]),
    })

    ratings = pd.DataFrame({
        "borrower_id": [1, 1],
        "agency": ["AGENCY_A", "AGENCY_A"],
        "rating_notch": [6, 99],
        "outlook": ["stable", "negative"],
        "watch": [None, "watch_negative"],
        "action_type": ["assigned", "downgrade"],
        "action_date": pd.to_datetime(["2025-01-10", "2025-08-10"]),
        "available_date": pd.to_datetime(["2025-01-10", "2025-08-10"]),
        "rationale_tone_score": [0.2, -0.8],
    })

    result = build(snapshots, ratings=ratings)

    assert result["current_rating_notch"].iloc[0] == 6
    assert result["rating_downgrade_count"].iloc[0] == 0


def test_build_excludes_default_actions():
    snapshots = pd.DataFrame({
        "borrower_id": [1],
        "as_of_date": pd.to_datetime(["2025-06-30"]),
    })

    ratings = pd.DataFrame({
        "borrower_id": [1],
        "agency": ["AGENCY_A"],
        "rating_notch": [99],
        "outlook": ["negative"],
        "watch": [None],
        "action_type": ["default"],
        "action_date": pd.to_datetime(["2025-03-10"]),
        "available_date": pd.to_datetime(["2025-03-10"]),
        "rationale_tone_score": [-0.9],
    })

    result = build(snapshots, ratings=ratings)

    assert pd.isna(result["current_rating_notch"].iloc[0])
    assert result["rating_action_count"].iloc[0] == 0


def test_build_returns_missing_values_when_no_rating_is_available():
    snapshots = pd.DataFrame({
        "borrower_id": [1],
        "as_of_date": pd.to_datetime(["2025-01-31"]),
    })

    ratings = pd.DataFrame({
        "borrower_id": [1],
        "agency": ["AGENCY_A"],
        "rating_notch": [6],
        "outlook": ["stable"],
        "watch": [None],
        "action_type": ["assigned"],
        "action_date": pd.to_datetime(["2025-03-10"]),
        "available_date": pd.to_datetime(["2025-03-10"]),
        "rationale_tone_score": [0.2],
    })

    result = build(snapshots, ratings=ratings)

    assert pd.isna(result["current_rating_notch"].iloc[0])
    assert result["rating_action_count"].iloc[0] == 0
    assert pd.isna(result["rating_negative_outlook"].iloc[0])


def test_build_requires_rating_records():
    snapshots = pd.DataFrame({
        "borrower_id": [1],
        "as_of_date": pd.to_datetime(["2025-06-30"]),
    })

    with pytest.raises(ValueError, match="Rating records must be provided"):
        build(snapshots)