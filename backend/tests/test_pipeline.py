from datetime import UTC, date, datetime, timedelta

import pytest

from app.db.models import (
    Borrower,
    BorrowerEvent,
    FinancialStatement,
    BorrowerSnapshot,
    DefaultEvent,
    PipelineRun,
    Sector,
)
from app.extensions import db
from app.services.pipeline_service import PipelineBusy, run_snapshot_pipeline

# sqlite3's default date adapters are deprecated in Python 3.12+; harmless for these in-memory tests
pytestmark = pytest.mark.filterwarnings("ignore:The default (date|datetime) adapter:DeprecationWarning")

QUARTER_ENDS = [date(2024, 3, 31), date(2024, 6, 30), date(2024, 9, 30), date(2024, 12, 31),
                date(2025, 3, 31), date(2025, 6, 30), date(2025, 9, 30), date(2025, 12, 31)]


def _seed(with_financials: bool = True):
    """3 borrowers: B1 defaults on 2025-05-10, B2 and B3 stay healthy."""
    sector = Sector(name="NBFC")
    db.session.add(sector)
    db.session.flush()
    borrowers = [Borrower(borrower_code=f"B{i}", name=f"Borrower {i}", sector_id=sector.id) for i in (1, 2, 3)]
    db.session.add_all(borrowers)
    db.session.flush()
    if with_financials:
        for b in borrowers:
            for q in QUARTER_ENDS:
                db.session.add(FinancialStatement(borrower_id=b.id, period_end_date=q, available_date=q + timedelta(days=45),
                                                  revenue=1000, ebitda=200, ebit=160, interest_expense=40, total_debt=2400))
    event = BorrowerEvent(borrower_id=borrowers[0].id, event_type="payment_default",
                          event_date=date(2025, 5, 10), available_date=date(2025, 5, 11))
    db.session.add(event)
    db.session.flush()
    db.session.add(DefaultEvent(borrower_id=borrowers[0].id, default_type="payment_default",
                                default_date=date(2025, 5, 10), available_date=date(2025, 5, 11),
                                source_event_id=event.id, reconciliation_status="matched", is_approved=True))
    db.session.commit()
    return borrowers


def test_run_writes_labelled_snapshots_and_records_the_run(app):
    b1, b2, _ = _seed()
    run = run_snapshot_pipeline()

    assert run.status == "done" and run.finished_at is not None
    assert run.stats["borrowers"] == 3
    assert run.stats["reconciliation"]["matched"] == 1
    assert run.stats["snapshots"] == db.session.query(BorrowerSnapshot).count()

    # B1 defaults 2025-05-10: snapshots of 2025-02-28 .. 2025-04-30 fall in the 3-month window
    labels = {s.as_of_date: s.default_3m for s in db.session.query(BorrowerSnapshot).filter_by(borrower_id=b1.id)}
    assert labels[date(2025, 2, 28)] is True and labels[date(2025, 4, 30)] is True
    assert labels[date(2025, 1, 31)] is False
    already = db.session.query(BorrowerSnapshot).filter_by(borrower_id=b1.id, as_of_date=date(2025, 5, 31)).one()
    assert already.is_active is False
    # healthy borrower: no positives
    assert not any(s.default_3m for s in db.session.query(BorrowerSnapshot).filter_by(borrower_id=b2.id))
    # no snapshot before the first results were public (period end + 45 days)
    first = db.session.query(db.func.min(BorrowerSnapshot.as_of_date)).scalar()
    assert first >= date(2024, 5, 15)


def test_running_twice_is_idempotent(app):
    _seed()
    first = run_snapshot_pipeline()
    n = db.session.query(BorrowerSnapshot).count()
    second = run_snapshot_pipeline()
    assert db.session.query(BorrowerSnapshot).count() == n
    assert first.stats["snapshots"] == second.stats["snapshots"]
    assert db.session.query(PipelineRun).count() == 2


def test_bad_data_marks_run_failed_and_writes_nothing(app):
    _seed(with_financials=False)
    run = run_snapshot_pipeline()
    assert run.status == "failed" and "Data quality" in run.error
    assert db.session.query(BorrowerSnapshot).count() == 0


def test_concurrent_run_is_refused_but_stale_run_is_ignored(app):
    _seed()
    db.session.add(PipelineRun(pipeline="snapshots", status="running"))
    db.session.commit()
    with pytest.raises(PipelineBusy):
        run_snapshot_pipeline()

    stale = db.session.query(PipelineRun).one()
    stale.started_at = datetime.now(UTC).replace(tzinfo=None) - timedelta(hours=2)
    db.session.commit()
    assert run_snapshot_pipeline().status == "done"


def test_api_run_list_and_summary(client, app):
    _seed()
    resp = client.post("/api/pipeline/snapshots")
    assert resp.status_code == 201
    run = resp.get_json()
    assert run["status"] == "done" and run["stats"]["borrowers"] == 3

    assert client.get(f"/api/pipeline/runs/{run['id']}").get_json()["id"] == run["id"]
    assert client.get("/api/pipeline/runs/999").status_code == 404
    assert [r["id"] for r in client.get("/api/pipeline/runs").get_json()] == [run["id"]]

    summary = client.get("/api/pipeline/snapshots/summary").get_json()
    assert summary["total"] == run["stats"]["snapshots"]
    assert summary["borrowers"] == 3
    assert summary["positive_active"] == run["stats"]["positive"]
    assert summary["already_in_default"] == run["stats"]["already_in_default"]
    assert summary["negative_active"] == run["stats"]["negative"]


def test_api_returns_409_when_busy_and_500_when_failed(client, app):
    _seed(with_financials=False)
    failed = client.post("/api/pipeline/snapshots")
    assert failed.status_code == 500 and failed.get_json()["status"] == "failed"

    db.session.add(PipelineRun(pipeline="snapshots", status="running"))
    db.session.commit()
    busy = client.post("/api/pipeline/snapshots")
    assert busy.status_code == 409 and "already running" in busy.get_json()["error"]
