import pandas as pd

from borrower_risk_ml.labels.reconciliation import plan_updates, reconcile, summarize


def _derived(rows):
    """rows: (borrower_id, default_date, default_type, source)"""
    df = pd.DataFrame(rows, columns=["borrower_id", "default_date", "default_type", "source"])
    df["available_date"] = df["default_date"]
    df["source_event_id"] = range(1, len(df) + 1)
    return df.astype({"default_date": "datetime64[ns]", "available_date": "datetime64[ns]"})


def _recorded(rows):
    return pd.DataFrame(rows, columns=["default_event_id", "borrower_id", "default_date", "default_type"]).astype(
        {"default_date": "datetime64[ns]"}
    )


def test_all_four_statuses():
    derived = _derived([
        (1, "2025-03-01", "payment_default", "borrower_events"),   # matches record (20 days apart)
        (2, "2025-03-01", "payment_default", "borrower_events"),   # record is a year later
        (4, "2025-06-01", "rating_d", "credit_ratings"),           # not recorded
    ])
    recorded = _recorded([
        (10, 1, "2025-03-21", "payment_default"),
        (11, 2, "2026-03-01", "payment_default"),
        (12, 3, "2025-01-01", "payment_default"),                  # not derived
    ])
    report = reconcile(derived, recorded, tolerance_days=45).set_index("borrower_id")
    assert report["status"].to_dict() == {
        1: "matched", 2: "date_mismatch", 3: "missing_in_derived", 4: "extra_in_derived"
    }
    assert report.loc[1, "days_diff"] == -20
    assert summarize(report.reset_index()) == {
        "matched": 1, "date_mismatch": 1, "missing_in_derived": 1, "extra_in_derived": 1, "type_differs": 0
    }


def _first(rows):
    return pd.DataFrame(
        rows, columns=["borrower_id", "default_date", "available_date", "default_type", "source", "source_event_id"]
    ).astype({"default_date": "datetime64[ns]", "available_date": "datetime64[ns]"})


def test_type_difference_is_flagged_even_when_dates_match():
    derived = _first([(1, "2025-03-01", "2025-03-02", "bankruptcy", "borrower_events", 7)])
    recorded = _recorded([(10, 1, "2025-03-20", "payment_default")])
    report = reconcile(derived, recorded)
    assert report.loc[0, "status"] == "matched"
    assert report.loc[0, "type_match"] == False  # noqa: E712
    assert summarize(report)["type_differs"] == 1


def test_plan_updates_covers_every_status():
    derived = _first([
        (1, "2025-03-01", "2025-03-02", "payment_default", "borrower_events", 7),
        (2, "2025-03-01", "2025-03-02", "payment_default", "borrower_events", 8),
        (4, "2025-06-01", "2025-06-01", "rating_d", "credit_ratings", 99),
    ])
    recorded = _recorded([
        (10, 1, "2025-03-05", "payment_default"),
        (11, 2, "2026-03-01", "payment_default"),
        (12, 3, "2025-01-01", "payment_default"),
    ])
    updates, inserts = plan_updates(reconcile(derived, recorded), "v1")
    by_id = {u["default_event_id"]: u for u in updates}
    assert by_id[10]["reconciliation_status"] == "matched" and by_id[10]["notes"] is None
    assert by_id[11]["reconciliation_status"] == "pending" and "Date mismatch" in by_id[11]["notes"]
    assert by_id[12]["reconciliation_status"] == "pending" and "not found" in by_id[12]["notes"]
    assert len(inserts) == 1
    ins = inserts[0]
    assert ins["borrower_id"] == 4 and ins["reconciliation_status"] == "added" and ins["is_approved"] is False
    assert ins["source_event_id"] is None  # a rating id must not be stored as a borrower_events id
