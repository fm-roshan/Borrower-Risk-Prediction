"""Reconcile derived default events against the recorded default_events table (plan day 3)."""

import pandas as pd

STATUSES = ["matched", "date_mismatch", "missing_in_derived", "extra_in_derived"]


def reconcile(derived_first: pd.DataFrame, recorded: pd.DataFrame, tolerance_days: int = 45) -> pd.DataFrame:
    """One row per borrower present in either side.

    status:
      matched            both sides have a default and the dates are within tolerance_days
      date_mismatch      both sides have a default but the dates differ by more than tolerance_days
      missing_in_derived recorded default that the definition did not find (check the definition)
      extra_in_derived   default found by the definition but not recorded (candidate to add)

    type_match is True/False when both sides exist, else empty. A "matched" row can still have
    type_match = False, e.g. an insolvency filing (bankruptcy) shortly before the missed payment.
    """
    d = derived_first[
        ["borrower_id", "default_date", "available_date", "default_type", "source", "source_event_id"]
    ].rename(
        columns={
            "default_date": "derived_date",
            "available_date": "derived_available_date",
            "default_type": "derived_type",
            "source": "derived_source",
            "source_event_id": "derived_source_event_id",
        }
    )
    r = (
        recorded.sort_values("default_date")
        .drop_duplicates("borrower_id", keep="first")[["borrower_id", "default_event_id", "default_date", "default_type"]]
        .rename(columns={"default_date": "recorded_date", "default_type": "recorded_type"})
    )
    out = d.merge(r, on="borrower_id", how="outer")
    out["days_diff"] = (out["derived_date"] - out["recorded_date"]).dt.days

    def status(row) -> str:
        if pd.isna(row["recorded_date"]):
            return "extra_in_derived"
        if pd.isna(row["derived_date"]):
            return "missing_in_derived"
        return "matched" if abs(row["days_diff"]) <= tolerance_days else "date_mismatch"

    out["status"] = out.apply(status, axis=1)
    both = out["derived_type"].notna() & out["recorded_type"].notna()
    out["type_match"] = pd.Series(pd.NA, index=out.index, dtype="boolean")
    out.loc[both, "type_match"] = out.loc[both, "derived_type"] == out.loc[both, "recorded_type"]
    return out.sort_values("borrower_id").reset_index(drop=True)


def summarize(report: pd.DataFrame) -> dict[str, int]:
    counts = report["status"].value_counts()
    out = {s: int(counts.get(s, 0)) for s in STATUSES}
    out["type_differs"] = int((report["type_match"] == False).sum())  # noqa: E712
    return out


def plan_updates(report: pd.DataFrame, definition_version: str) -> tuple[list[dict], list[dict]]:
    """Translate a report into DB changes for default_events.

    Returns (updates, inserts):
      updates  recorded rows: reconciliation_status = matched, or left pending with a note
      inserts  extra_in_derived defaults, added as status 'added' and NOT approved (needs business review)
    """
    updates, inserts = [], []
    for row in report.itertuples():
        if row.status == "extra_in_derived":
            inserts.append(
                dict(
                    borrower_id=int(row.borrower_id),
                    default_type=row.derived_type,
                    default_date=row.derived_date.date(),
                    available_date=row.derived_available_date.date(),
                    source=row.derived_source,
                    source_event_id=None if row.derived_source == "credit_ratings" or pd.isna(row.derived_source_event_id)
                    else int(row.derived_source_event_id),
                    reconciliation_status="added",
                    is_approved=False,
                    definition_version=definition_version,
                    notes="Added by reconciliation: found by the definition but not in the recorded defaults",
                )
            )
        elif row.status == "matched":
            note = None
            if row.type_match is False or row.type_match == False:  # noqa: E712
                note = (
                    f"Derived {row.derived_type} on {row.derived_date.date()} ({row.days_diff:+d} days) vs "
                    f"recorded {row.recorded_type}; dates within tolerance"
                )
            updates.append(dict(default_event_id=int(row.default_event_id), reconciliation_status="matched", notes=note))
        elif row.status == "date_mismatch":
            updates.append(
                dict(
                    default_event_id=int(row.default_event_id),
                    reconciliation_status="pending",
                    notes=f"Date mismatch: derived {row.derived_date.date()} vs recorded {row.recorded_date.date()}",
                )
            )
        else:  # missing_in_derived
            updates.append(
                dict(
                    default_event_id=int(row.default_event_id),
                    reconciliation_status="pending",
                    notes="Recorded default not found by the definition; review the definition or the record",
                )
            )
    return updates, inserts
