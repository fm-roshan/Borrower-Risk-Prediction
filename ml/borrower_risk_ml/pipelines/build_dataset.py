"""Derive defaults, reconcile them, build point-in-time snapshots and write labelled rows to borrower_snapshots.

Run:  python -m borrower_risk_ml.pipelines.build_dataset
Safe to re-run: snapshots are upserted on (borrower_id, as_of_date).
"""

from datetime import datetime, timezone

import pandas as pd
from sqlalchemy import text

from borrower_risk_ml.config import load_config
from borrower_risk_ml.data import extract
from borrower_risk_ml.data.db import get_engine
from borrower_risk_ml.labels.default_events import first_default_per_borrower, identify_default_events
from borrower_risk_ml.labels.labels import build_default_3m
from borrower_risk_ml.labels.reconciliation import reconcile, summarize
from borrower_risk_ml.snapshots.point_in_time import build_snapshot_grid
from borrower_risk_ml.snapshots.quality import DataQualityError, check_snapshots

UPSERT = text(
    """
    INSERT INTO borrower_snapshots
        (borrower_id, as_of_date, is_active, default_3m, default_3m_event_id, label_version, created_at)
    VALUES (:borrower_id, :as_of_date, :is_active, :default_3m, :default_3m_event_id, :label_version, :created_at)
    ON CONFLICT (borrower_id, as_of_date) DO UPDATE SET
        is_active = EXCLUDED.is_active,
        default_3m = EXCLUDED.default_3m,
        default_3m_event_id = EXCLUDED.default_3m_event_id,
        label_version = EXCLUDED.label_version
    """
)


def build_snapshots(borrowers, financials, borrower_events, ratings, recorded, definition):
    """Pure function (no DB): returns (snapshots, reconciliation_report, first_defaults)."""
    horizon = definition["horizon_months"]
    snap_cfg = definition["snapshots"]

    events = identify_default_events(borrower_events, ratings, definition)
    first = first_default_per_borrower(events)
    report = reconcile(first, recorded, definition["reconciliation"]["date_tolerance_days"])

    data_end = financials["period_end_date"].max()
    first_available = financials.groupby("borrower_id")["available_date"].min()
    grid = build_snapshot_grid(borrowers, first_available, data_end, snap_cfg["frequency"])

    snaps = build_default_3m(grid, first, data_end, horizon)
    if snap_cfg["exclude_already_defaulted"]:
        snaps = snaps[~snaps["already_in_default"]]

    # link positive labels to the recorded default event, when one exists
    recorded_id = report.set_index("borrower_id")["default_event_id"]
    snaps = snaps.assign(
        is_active=~snaps["already_in_default"],
        default_3m_event_id=snaps["borrower_id"].map(recorded_id).where(snaps["default_3m"].fillna(False).astype(bool)),
        label_version=definition["definition_version"],
    )
    return snaps.reset_index(drop=True), report, first


def write_snapshots(engine, snaps: pd.DataFrame) -> int:
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    rows = [
        dict(
            borrower_id=int(r.borrower_id),
            as_of_date=r.as_of_date.date(),
            is_active=bool(r.is_active),
            default_3m=None if pd.isna(r.default_3m) else bool(r.default_3m),
            default_3m_event_id=None if pd.isna(r.default_3m_event_id) else int(r.default_3m_event_id),
            label_version=r.label_version,
            created_at=now,
        )
        for r in snaps.itertuples()
    ]
    with engine.begin() as conn:
        conn.execute(UPSERT, rows)
    return len(rows)


def run(engine=None, definition: dict | None = None) -> dict:
    """Build and write labelled snapshots. Returns a summary dict (JSON-serialisable).

    Raises DataQualityError, before writing anything, if the snapshots fail a blocking check.
    """
    definition = definition or load_config("default_definition")
    engine = engine or get_engine()
    financials = extract.load_financials(engine)
    snaps, report, _ = build_snapshots(
        extract.load_borrowers(engine),
        financials,
        extract.load_borrower_events(engine),
        extract.load_ratings(engine),
        extract.load_default_events(engine),
        definition,
    )
    errors, warnings = check_snapshots(snaps, financials, definition["horizon_months"])
    if errors:
        raise DataQualityError(errors)
    n = write_snapshots(engine, snaps)
    active = snaps[snaps["is_active"]]
    labelled = active["default_3m"].dropna().astype(bool)  # new defaults only: already-defaulted rows are separate
    return {
        "definition_version": definition["definition_version"],
        "snapshots": n,
        "borrowers": int(snaps["borrower_id"].nunique()),
        "positive": int(labelled.sum()),
        "negative": int((~labelled).sum()),
        "unlabelled": int(snaps["default_3m"].isna().sum()),
        "active": int(len(active)),
        "already_in_default": int(len(snaps) - len(active)),
        "reconciliation": summarize(report),
        "warnings": warnings,
    }


def main() -> None:
    result = run()
    print("Default reconciliation:", result["reconciliation"])
    print(
        f"Wrote {result['snapshots']} snapshots for {result['borrowers']} borrowers | "
        f"active: {result['active']} (default_3m {result['positive']} positive, {result['negative']} negative) | "
        f"already in default: {result['already_in_default']} | unlabelled: {result['unlabelled']}"
    )
    for w in result["warnings"]:
        print("WARNING:", w)


if __name__ == "__main__":
    main()
