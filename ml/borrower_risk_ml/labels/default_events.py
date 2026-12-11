"""Business-approved default-event logic (configs/default_definition.yaml), plan day 2."""

import pandas as pd

COLUMNS = ["borrower_id", "default_date", "available_date", "default_type", "source", "source_event_id"]


def identify_default_events(
    borrower_events: pd.DataFrame, ratings: pd.DataFrame, definition: dict
) -> pd.DataFrame:
    """Return every qualifying default event (a borrower can have several).

    Sources: borrower_events whose event_type is listed in the definition, and rating actions that are
    a default action or at/below the minimum notch (D / SD).
    """
    type_map = definition["borrower_events"]
    ev = borrower_events[borrower_events["event_type"].isin(type_map)]
    from_events = pd.DataFrame(
        {
            "borrower_id": ev["borrower_id"],
            "default_date": ev["event_date"],
            "available_date": ev["available_date"],
            "default_type": ev["event_type"].map(type_map),
            "source": "borrower_events",
            "source_event_id": ev["event_id"],
        }
    )

    rule = definition["rating"]
    is_default = ratings["action_type"].isin(rule["action_types"]) | (ratings["rating_notch"] >= rule["min_notch"])
    rt = ratings[is_default]
    from_ratings = pd.DataFrame(
        {
            "borrower_id": rt["borrower_id"],
            "default_date": rt["action_date"],
            "available_date": rt["available_date"],
            "default_type": "rating_d",
            "source": "credit_ratings",
            "source_event_id": rt["rating_id"],
        }
    )

    out = pd.concat([from_events, from_ratings], ignore_index=True)
    return out.sort_values(["borrower_id", "default_date"]).reset_index(drop=True)[COLUMNS]


def first_default_per_borrower(events: pd.DataFrame) -> pd.DataFrame:
    """Earliest qualifying event per borrower: this date drives the default_3m label."""
    return (
        events.sort_values(["borrower_id", "default_date"])
        .drop_duplicates("borrower_id", keep="first")
        .reset_index(drop=True)
    )
