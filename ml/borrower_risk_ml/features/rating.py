"""Point-in-time credit rating features."""

import pandas as pd


def build(snapshots: pd.DataFrame, **sources: pd.DataFrame) -> pd.DataFrame:
    """Build credit rating features available as of each borrower snapshot."""

    required_snapshot_columns = {"borrower_id", "as_of_date"}
    missing = required_snapshot_columns - set(snapshots.columns)

    if missing:
        raise ValueError(
            f"Snapshots missing required columns: {sorted(missing)}"
        )

    ratings = sources.get("ratings")

    if ratings is None:
        raise ValueError("Rating records must be provided as sources['ratings'].")

    required_rating_columns = {
        "borrower_id",
        "agency",
        "rating_notch",
        "outlook",
        "watch",
        "action_type",
        "available_date",
        "rationale_tone_score",
    }
    missing = required_rating_columns - set(ratings.columns)

    if missing:
        raise ValueError(
            f"Rating records missing required columns: {sorted(missing)}"
        )

    snapshots = snapshots.copy()
    ratings = ratings.copy()

    snapshots["as_of_date"] = pd.to_datetime(snapshots["as_of_date"])
    ratings["available_date"] = pd.to_datetime(ratings["available_date"])

    results = []

    for _, snapshot in snapshots.iterrows():
        borrower_id = snapshot["borrower_id"]
        as_of_date = snapshot["as_of_date"]

        # Only use rating information available by this snapshot date.
        history = ratings[
            (ratings["borrower_id"] == borrower_id)
            & (ratings["available_date"] <= as_of_date)
        ].copy()

        # Default actions are not included in ordinary rating features.
        history = history[
            history["action_type"].str.lower() != "default"
        ]

        if history.empty:
            results.append({
                "borrower_id": borrower_id,
                "as_of_date": as_of_date,
                "current_rating_notch": float("nan"),
                "rating_downgrade_count": 0,
                "rating_upgrade_count": 0,
                "rating_negative_outlook": float("nan"),
                "rating_watch_negative": float("nan"),
                "rating_action_count": 0,
                "rating_rationale_tone": float("nan"),
            })
            continue

        # Count historical actions available by the snapshot date.
        downgrade_count = (
            history["action_type"].str.lower() == "downgrade"
        ).sum()

        upgrade_count = (
            history["action_type"].str.lower() == "upgrade"
        ).sum()

        # Retain the latest rating separately for each agency.
        latest = (
            history.sort_values(["available_date", "action_date"])
            .groupby("agency", sort=False)
            .tail(1)
        )

        negative_outlook = latest["outlook"].str.lower().eq("negative")

        negative_watch = latest["watch"].str.lower().eq("watch_negative")

        results.append({
            "borrower_id": borrower_id,
            "as_of_date": as_of_date,
            "current_rating_notch": latest["rating_notch"].max(),
            "rating_downgrade_count": int(downgrade_count),
            "rating_upgrade_count": int(upgrade_count),
            "rating_negative_outlook": (
                int(negative_outlook.any())
                if latest["outlook"].notna().any()
                else float("nan")
            ),
            "rating_watch_negative": (
                int(negative_watch.any())
                if latest["watch"].notna().any()
                else float("nan")
            ),
            "rating_action_count": len(history),
            "rating_rationale_tone": latest["rationale_tone_score"].mean(),
        })

    return pd.DataFrame(results)
