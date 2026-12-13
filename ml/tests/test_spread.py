
import pandas as pd

from borrower_risk_ml.features.spread import build


def test_build_calculates_current_borrower_spread():
    snapshots = pd.DataFrame({
        "borrower_id": [1],
        "as_of_date": pd.to_datetime(["2025-06-30"]),
    })

    spreads = pd.DataFrame({
        "id": [1, 2],
        "borrower_id": [1, 1],
        "instrument_id": [101, 102],
        "as_of_date": pd.to_datetime([
            "2025-06-30",
            "2025-06-30",
        ]),
        "available_date": pd.to_datetime([
            "2025-06-30",
            "2025-06-30",
        ]),
        "spread_bps": [150.0, 210.0],
        "bid_ask_bps": [20.0, 30.0],
        "modified_duration": [2.0, 4.0],
        "collateral_cover": [1.2, 1.8],
    })

    result = build(snapshots, spreads=spreads)

    assert result["current_spread_bps"].iloc[0] == 180.0
    assert result["max_spread_bps"].iloc[0] == 210.0
    assert result["current_bid_ask_bps"].iloc[0] == 25.0
    assert result["current_modified_duration"].iloc[0] == 3.0
    assert result["current_collateral_cover"].iloc[0] == 1.5

def test_build_does_not_use_future_market_records():
    snapshots = pd.DataFrame({
        "borrower_id": [1],
        "as_of_date": pd.to_datetime(["2025-06-30"]),
    })

    spreads = pd.DataFrame({
        "id": [1, 2],
        "borrower_id": [1, 1],
        "instrument_id": [101, 101],
        "as_of_date": pd.to_datetime([
            "2025-06-30",
            "2025-09-30",
        ]),
        "available_date": pd.to_datetime([
            "2025-06-30",
            "2025-09-30",
        ]),
        "spread_bps": [150.0, 999.0],
        "bid_ask_bps": [20.0, 99.0],
        "modified_duration": [2.0, 9.0],
        "collateral_cover": [1.2, 9.0],
    })

    result = build(snapshots, spreads=spreads)

    assert result["current_spread_bps"].iloc[0] == 150.0
    assert result["current_bid_ask_bps"].iloc[0] == 20.0

def test_build_calculates_historical_spread_changes():
    snapshots = pd.DataFrame({
        "borrower_id": [1],
        "as_of_date": pd.to_datetime(["2025-06-30"]),
    })

    spreads = pd.DataFrame({
        "id": [1, 2, 3],
        "borrower_id": [1, 1, 1],
        "instrument_id": [101, 101, 101],
        "as_of_date": pd.to_datetime([
            "2024-12-31",
            "2025-03-31",
            "2025-06-30",
        ]),
        "available_date": pd.to_datetime([
            "2024-12-31",
            "2025-03-31",
            "2025-06-30",
        ]),
        "spread_bps": [140.0, 160.0, 180.0],
        "bid_ask_bps": [20.0, 22.0, 24.0],
        "modified_duration": [2.0, 2.0, 2.0],
        "collateral_cover": [1.0, 1.0, 1.0],
    })

    result = build(snapshots, spreads=spreads)

    assert result["spread_change_3m_bps"].iloc[0] == 40.0
    assert pd.isna(result["spread_change_6m_bps"].iloc[0])