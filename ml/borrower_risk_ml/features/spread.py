
"""Point-in-time credit spread features aggregated at borrower level."""

import pandas as pd


SPREAD_VALUE_COLUMNS = [
    "spread_bps",
    "bid_ask_bps",
    "modified_duration",
    "collateral_cover",
]


def _latest_instrument_records(
    records: pd.DataFrame,
) -> pd.DataFrame:
    """Return the latest eligible market record for each instrument."""

    return (
        records.sort_values(["as_of_date", "available_date", "id"])
        .groupby("instrument_id", as_index=False)
        .tail(1)
    )


def _aggregate_spreads(records: pd.DataFrame) -> dict:
    """Aggregate instrument-level market values into borrower-level values."""

    return {
        "current_spread_bps": records["spread_bps"].mean(),
        "max_spread_bps": records["spread_bps"].max(),
        "current_bid_ask_bps": records["bid_ask_bps"].mean(),
        "current_modified_duration": records["modified_duration"].mean(),
        "current_collateral_cover": records["collateral_cover"].mean(),
    }


def build(snapshots: pd.DataFrame, **sources: pd.DataFrame) -> pd.DataFrame:
    """Build borrower-level spread features using point-in-time market data."""

    required_snapshot_columns = {"borrower_id", "as_of_date"}
    missing = required_snapshot_columns - set(snapshots.columns)

    if missing:
        raise ValueError(
            f"Snapshots missing required columns: {sorted(missing)}"
        )

    spreads = sources.get("spreads")

    if spreads is None:
        raise ValueError(
            "Spread records must be provided as sources['spreads']."
        )

    required_spread_columns = {
        "id",
        "borrower_id",
        "instrument_id",
        "as_of_date",
        "available_date",
        *SPREAD_VALUE_COLUMNS,
    }
    missing = required_spread_columns - set(spreads.columns)

    if missing:
        raise ValueError(
            f"Spread records missing required columns: {sorted(missing)}"
        )

    snapshots = snapshots.copy()
    spreads = spreads.copy()

    snapshots["as_of_date"] = pd.to_datetime(snapshots["as_of_date"])
    spreads["as_of_date"] = pd.to_datetime(spreads["as_of_date"])
    spreads["available_date"] = pd.to_datetime(spreads["available_date"])

    results = []

    for _, snapshot in snapshots.iterrows():
        borrower_id = snapshot["borrower_id"]
        as_of_date = snapshot["as_of_date"]

        history = spreads[
            (spreads["borrower_id"] == borrower_id)
            & (spreads["as_of_date"] <= as_of_date)
            & (spreads["available_date"] <= as_of_date)
        ].copy()

        current = _latest_instrument_records(history)

        row = {
            "borrower_id": borrower_id,
            "as_of_date": as_of_date,
            **{
                feature: float("nan")
                for feature in [
                    "current_spread_bps",
                    "max_spread_bps",
                    "spread_change_3m_bps",
                    "spread_change_6m_bps",
                    "current_bid_ask_bps",
                    "current_modified_duration",
                    "current_collateral_cover",
                ]
            },
        }

        if current.empty:
            results.append(row)
            continue

        row.update(_aggregate_spreads(current))

        for months in [3, 6]:
            comparison_date = as_of_date - pd.DateOffset(months=months)

            historical = spreads[
                (spreads["borrower_id"] == borrower_id)
                & (spreads["as_of_date"] <= comparison_date)
                & (spreads["available_date"] <= comparison_date)
            ].copy()

            previous = _latest_instrument_records(historical)

            # Compare only instruments observed in both periods.
            common_instruments = set(current["instrument_id"]) & set(
                previous["instrument_id"]
            )

            current_common = current[
                current["instrument_id"].isin(common_instruments)
            ]
            previous_common = previous[
                previous["instrument_id"].isin(common_instruments)
            ]

            current_average = current_common["spread_bps"].mean()
            previous_average = previous_common["spread_bps"].mean()

            if pd.notna(current_average) and pd.notna(previous_average):
                row[f"spread_change_{months}m_bps"] = (
                    current_average - previous_average
                )

        results.append(row)

    return pd.DataFrame(results)
