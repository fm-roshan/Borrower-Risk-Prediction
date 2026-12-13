
"""Point-in-time financial trend features."""

import pandas as pd


TREND_COLUMNS = [
    "debt_to_ebitda",
    "interest_coverage",
    "revenue_growth_yoy_pct",
    "ebitda_margin_pct",
]

TREND_MONTHS = [3, 6]


def build(snapshots: pd.DataFrame, **sources: pd.DataFrame) -> pd.DataFrame:
    """Build financial trend features using point-in-time records."""

    required_snapshot_columns = {"borrower_id", "as_of_date"}
    missing = required_snapshot_columns - set(snapshots.columns)

    if missing:
        raise ValueError(
            f"Snapshots missing required columns: {sorted(missing)}"
        )

    financials = sources.get("financials")

    if financials is None:
        raise ValueError(
            "Financial records must be provided as sources['financials']."
        )

    required_financial_columns = {
        "borrower_id",
        "period_end_date",
        "available_date",
        *TREND_COLUMNS,
    }
    missing = required_financial_columns - set(financials.columns)

    if missing:
        raise ValueError(
            f"Financial records missing required columns: {sorted(missing)}"
        )

    snapshots = snapshots.copy()
    financials = financials.copy()

    snapshots["as_of_date"] = pd.to_datetime(snapshots["as_of_date"])
    financials["period_end_date"] = pd.to_datetime(
        financials["period_end_date"]
    )
    financials["available_date"] = pd.to_datetime(
        financials["available_date"]
    )

    results = []

    for _, snapshot in snapshots.iterrows():
        borrower_id = snapshot["borrower_id"]
        as_of_date = snapshot["as_of_date"]

        # Financial information available by the snapshot date.
        history = financials[
            (financials["borrower_id"] == borrower_id)
            & (financials["available_date"] <= as_of_date)
            & (financials["period_end_date"] <= as_of_date)
        ].copy()

        row = {
            "borrower_id": borrower_id,
            "as_of_date": as_of_date,
        }

        for column in TREND_COLUMNS:
            row[f"{column}_change_3m"] = float("nan")
            row[f"{column}_change_6m"] = float("nan")

        if history.empty:
            results.append(row)
            continue

        # Select the latest available record for the current snapshot.
        current = (
            history.sort_values(
                ["period_end_date", "available_date"]
            ).iloc[-1]
        )

        for months in TREND_MONTHS:
            comparison_date = as_of_date - pd.DateOffset(months=months)

            # Historical record must have been available by the
            # historical comparison date, not merely by today.
            historical = financials[
                (financials["borrower_id"] == borrower_id)
                & (financials["period_end_date"] <= comparison_date)
                & (financials["available_date"] <= comparison_date)
            ].copy()

            if historical.empty:
                continue

            previous = (
                historical.sort_values(
                    ["period_end_date", "available_date"]
                ).iloc[-1]
            )

            for column in TREND_COLUMNS:
                current_value = current[column]
                previous_value = previous[column]

                if pd.notna(current_value) and pd.notna(previous_value):
                    row[f"{column}_change_{months}m"] = (
                        current_value - previous_value
                    )

        results.append(row)

    return pd.DataFrame(results)
