
"""Point-in-time borrower event features."""

import pandas as pd


EXCLUDED_EVENT_TYPES = {
    "payment_default",
    "insolvency_filing",
}


def build(snapshots: pd.DataFrame, **sources: pd.DataFrame) -> pd.DataFrame:
    """Build borrower event features using information available by each snapshot."""

    required_snapshot_columns = {"borrower_id", "as_of_date"}
    missing = required_snapshot_columns - set(snapshots.columns)

    if missing:
        raise ValueError(
            f"Snapshots missing required columns: {sorted(missing)}"
        )

    events = sources.get("events")

    if events is None:
        raise ValueError("Event records must be provided as sources['events'].")

    required_event_columns = {
        "borrower_id",
        "event_type",
        "available_date",
        "severity",
        "days_late",
    }
    missing = required_event_columns - set(events.columns)

    if missing:
        raise ValueError(
            f"Event records missing required columns: {sorted(missing)}"
        )

    snapshots = snapshots.copy()
    events = events.copy()

    snapshots["as_of_date"] = pd.to_datetime(snapshots["as_of_date"])
    events["available_date"] = pd.to_datetime(events["available_date"])

    events["event_type"] = events["event_type"].str.lower()
    events["severity"] = events["severity"].str.lower()

    # Exclude events that may directly reveal the default outcome.
    events = events[
        ~events["event_type"].isin(EXCLUDED_EVENT_TYPES)
    ].copy()

    results = []

    for _, snapshot in snapshots.iterrows():
        borrower_id = snapshot["borrower_id"]
        as_of_date = snapshot["as_of_date"]

        # Only use events available on or before the snapshot date.
        history = events[
            (events["borrower_id"] == borrower_id)
            & (events["available_date"] <= as_of_date)
        ].copy()

        recent_3m = history[
            history["available_date"] >= as_of_date - pd.DateOffset(months=3)
        ]

        recent_12m = history[
            history["available_date"] >= as_of_date - pd.DateOffset(months=12)
        ]

        results.append({
            "borrower_id": borrower_id,
            "as_of_date": as_of_date,
            "event_count_3m": len(recent_3m),
            "event_count_12m": len(recent_12m),
            "high_severity_event_count_12m": (
                recent_12m["severity"] == "high"
            ).sum(),
            "legal_case_count_12m": (
                recent_12m["event_type"] == "legal_case"
            ).sum(),
            "delayed_filing_count_12m": (
                recent_12m["event_type"] == "delayed_filing"
            ).sum(),
            "management_exit_count_12m": (
                recent_12m["event_type"].isin(
                    ["cfo_exit", "key_mgmt_exit"]
                )
            ).sum(),
            "max_days_late_12m": recent_12m["days_late"].max(),
        })

    return pd.DataFrame(results)
