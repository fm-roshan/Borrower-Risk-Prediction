"""Reconcile derived defaults against the recorded default_events table (plan day 3).

Run:
    python -m borrower_risk_ml.pipelines.reconcile_defaults                 # report only
    python -m borrower_risk_ml.pipelines.reconcile_defaults --out report.csv
    python -m borrower_risk_ml.pipelines.reconcile_defaults --apply         # write status back to default_events
"""

import argparse
from datetime import datetime, timezone

from sqlalchemy import text

from borrower_risk_ml.config import load_config
from borrower_risk_ml.data import extract
from borrower_risk_ml.data.db import get_engine
from borrower_risk_ml.labels.default_events import first_default_per_borrower, identify_default_events
from borrower_risk_ml.labels.reconciliation import plan_updates, reconcile, summarize

UPDATE = text(
    "UPDATE default_events SET reconciliation_status = :reconciliation_status, "
    "notes = COALESCE(:notes, notes) WHERE id = :default_event_id"
)
INSERT = text(
    """INSERT INTO default_events (borrower_id, default_type, default_date, available_date, source, source_event_id,
           reconciliation_status, is_approved, definition_version, notes, created_at)
       VALUES (:borrower_id, :default_type, :default_date, :available_date, :source, :source_event_id,
           :reconciliation_status, :is_approved, :definition_version, :notes, :created_at)"""
)


def run(apply: bool = False, out: str | None = None):
    definition = load_config("default_definition")
    engine = get_engine()
    events = identify_default_events(
        extract.load_borrower_events(engine), extract.load_ratings(engine), definition
    )
    report = reconcile(
        first_default_per_borrower(events),
        extract.load_default_events(engine),
        definition["reconciliation"]["date_tolerance_days"],
    )
    print("Reconciliation summary:", summarize(report))
    cols = ["borrower_id", "status", "derived_type", "recorded_type", "type_match", "derived_date", "recorded_date", "days_diff"]
    flagged = report[(report["status"] != "matched") | (report["type_match"] == False)]  # noqa: E712
    if len(flagged):
        print("\nNeeds review:")
        print(flagged[cols].to_string(index=False))
    if out:
        report.to_csv(out, index=False)
        print(f"\nFull report written to {out}")

    updates, inserts = plan_updates(report, definition["definition_version"])
    if not apply:
        print(f"\nDry run: would update {len(updates)} and insert {len(inserts)} default_events rows (use --apply).")
        return report
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    with engine.begin() as conn:
        if updates:
            conn.execute(UPDATE, updates)
        if inserts:
            conn.execute(INSERT, [{**row, "created_at": now} for row in inserts])
    print(f"\nApplied: updated {len(updates)}, inserted {len(inserts)} default_events rows.")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apply", action="store_true", help="write reconciliation status back to default_events")
    parser.add_argument("--out", help="write the full report to this CSV path")
    args = parser.parse_args()
    run(apply=args.apply, out=args.out)


if __name__ == "__main__":
    main()
