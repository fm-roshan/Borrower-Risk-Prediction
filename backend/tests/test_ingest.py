import io
from datetime import date
from types import SimpleNamespace

import pytest
from openpyxl import Workbook, load_workbook

from app.db.models import (Borrower, BorrowerEvent, BorrowerMarketData, CreditRating, FinancialStatement, Instrument,
                           InstrumentMarketData, Sector)
from app.extensions import db
from app.services import ingest_service

pytestmark = pytest.mark.filterwarnings("ignore:The default (date|datetime) adapter:DeprecationWarning")

B_HEAD = ["borrower_code", "name", "sector", "is_lender", "country", "issuer_group"]
F_HEAD = ["borrower_code", "period_end_date", "available_date", "revenue", "ebitda", "total_debt",
          "auditor_qualified_opinion", "gross_npa_amount", "gross_advances"]


R_HEAD = ["borrower_code", "action_date", "rating", "outlook", "watch_negative"]
M_HEAD = ["borrower_code", "as_of_date", "promoter_pledged_pct", "equity_price", "bond_spread_bps"]
E_HEAD = ["borrower_code", "event_date", "event_type", "days_late", "severity", "description"]


def workbook(borrowers=(), financials=(), b_head=B_HEAD, f_head=F_HEAD, drop_financials=False, ratings=None, market=None, events=None) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Borrowers"
    ws.append(b_head)
    for r in borrowers:
        ws.append(r)
    if not drop_financials:
        fs = wb.create_sheet("Financials")
        fs.append(f_head)
        for r in financials:
            fs.append(r)
    for title, head, rows in (("Ratings", R_HEAD, ratings), ("Market", M_HEAD, market), ("Events", E_HEAD, events)):
        if rows is not None:
            sh = wb.create_sheet(title)
            sh.append(head)
            for r in rows:
                sh.append(r)
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def post(client, content, query=""):
    return client.post(f"/api/ingest/borrowers{query}", data={"file": (io.BytesIO(content), "b.xlsx")},
                       content_type="multipart/form-data")


GOOD_B = [["B900", "Acme Finance", "NBFC", "yes", "India", "Acme Group"]]
GOOD_F = [["B900", "2026-06-30", "2026-08-10", 1000, 200, 2400, "no", 18, 900],
          ["B900", "2026-09-30", "2026-11-10", 1100, 210, 2500, "no", 20, 950]]


def test_template_has_sheets_and_example_rows(client):
    res = client.get("/api/ingest/template")
    assert res.status_code == 200
    wb = load_workbook(io.BytesIO(res.data))
    assert wb.sheetnames == ["Instructions", "Borrowers", "Financials", "Ratings", "Market", "Events"]
    assert [c.value for c in wb["Borrowers"][1]] == [c for c, *_ in ingest_service.BORROWER_COLUMNS]
    assert [c.value for c in wb["Financials"][1]] == [c for c, *_ in ingest_service.FINANCIAL_COLUMNS]
    # the unmodified template is itself a valid upload
    assert post(client, res.data, "?assess=false").status_code == 201


def test_upload_creates_then_updates(client):
    res = post(client, workbook(GOOD_B, GOOD_F), "?assess=false")
    body = res.get_json()
    assert res.status_code == 201
    assert (body["borrowers_created"], body["financial_rows_created"]) == (1, 2)
    b = db.session.execute(db.select(Borrower)).scalars().one()
    assert b.is_lender and db.session.get(Sector, b.sector_id).name == "NBFC"

    again = post(client, workbook(GOOD_B, [["B900", "2026-09-30", "2026-11-10", 1100, 210, 3000, "no", 20, 950]]), "?assess=false").get_json()
    assert (again["borrowers_created"], again["borrowers_updated"]) == (0, 1)
    assert (again["financial_rows_created"], again["financial_rows_updated"]) == (0, 1)
    assert db.session.scalar(db.select(db.func.count()).select_from(FinancialStatement)) == 2
    row = db.session.execute(db.select(FinancialStatement).where(FinancialStatement.period_end_date == date(2026, 9, 30))).scalars().one()
    assert float(row.total_debt) == 3000


def test_financials_only_for_existing_borrower(client):
    post(client, workbook(GOOD_B, GOOD_F), "?assess=false")
    res = post(client, workbook(financials=[["B900", "2026-12-31", "2027-02-10", 1200, 220, 2500, "no", 21, 1000]], drop_financials=False), "?assess=false")
    assert res.status_code == 201 and res.get_json()["financial_rows_created"] == 1


def test_bad_rows_write_nothing_and_report_every_problem(client):
    bad_f = [["B900", "2026-06-30", "2026-08-10", "abc", 200, 2400, "maybe", 18, 900],   # not a number, bad yes/no
             ["B900", "2026-09-30", "2026-09-01", 1100, 210, 2500, "no", 20, 950],       # available before period end
             ["B900", "2026-09-30", "2026-11-10", 1100, 210, 2500, "no", 20, 950],       # duplicate quarter
             ["B777", "2026-06-30", "2026-08-10", 1100, 210, 2500, "no", 20, 950],       # unknown borrower
             ["B900", "not-a-date", "2026-08-10", 1100, 210, 2500, "no", 20, 950],
             ["B900", "2026-03-31", "2026-05-10", -5, 210, 2500, "no", 20, 950],         # negative revenue
             ["B900", "2025-12-31", "2026-02-10", 1100, 210, 2500, "no", 2000, 950]]     # NPA more than advances
    bad_b = GOOD_B + [["B900", "Dup", "NBFC", "yes", None, None], ["B901", None, None, "x", None, None]]
    res = post(client, workbook(bad_b, bad_f))
    body = res.get_json()
    assert res.status_code == 422 and body["ok"] is False
    text = " | ".join(f'{e["sheet"]} r{e["row"]}: {e["message"]}' for e in body["errors"])
    for expected in ["repeated", "name is required", "sector is required", "is_lender 'x'", "'abc' is not a number",
                     "'maybe' must be yes or no", "before period_end_date", "not a valid date", "revenue cannot be negative", "cannot be more than gross_advances"]:
        assert expected in text, expected
    assert db.session.scalar(db.select(db.func.count()).select_from(Borrower)) == 0


def test_unknown_borrower_in_financials(client):
    res = post(client, workbook(financials=[["B777", "2026-06-30", "2026-08-10", 1000, 200, 2400, "no", 1, 10]]), "?assess=false")
    assert res.status_code == 422
    assert "not on the Borrowers sheet" in res.get_json()["errors"][0]["message"]


def test_missing_column_missing_sheet_and_garbage_file(client):
    res = post(client, workbook(GOOD_B, GOOD_F, f_head=["borrower_code", "period_end_date"]))
    assert res.status_code == 422 and "available_date" in res.get_json()["errors"][0]["message"]
    res = post(client, workbook(GOOD_B, drop_financials=True))
    assert 'Sheet "Financials" is missing' in res.get_json()["errors"][0]["message"]
    res = post(client, b"this is not excel")
    assert res.status_code == 422 and "Could not read" in res.get_json()["errors"][0]["message"]
    assert client.post("/api/ingest/borrowers").status_code == 400


def test_assessment_runs_pipeline_steps_and_returns_scores(client, monkeypatch):
    calls = []
    import app.api.ingest as api

    def fake_run(step):
        calls.append(step)
        return SimpleNamespace(status="done", error=None, id=1, pipeline=step, started_at=None, finished_at=None,
                               definition_version=None, stats={})

    ranked = [{"borrower_code": "B900", "borrower": "Acme Finance", "pd_3m": 0.04, "risk_band": "Medium",
               "rank": 3, "top_reasons": ["Debt is high"]}]
    monkeypatch.setattr(api, "run_pipeline", fake_run)
    monkeypatch.setattr(api, "ranked_borrowers", lambda limit: {"items": ranked})
    body = post(client, workbook(GOOD_B + [["B901", "No Data Ltd", "NBFC", "no", None, None]], GOOD_F)).get_json()
    assert calls == ["snapshots", "features", "score"]
    assert body["assessed"][0]["risk_band"] == "Medium"
    assert body["not_assessed"] == ["B901"]


def test_ratings_market_and_events_are_saved_and_updated(client):
    ratings = [["B900", "2025-06-10", "A-", "stable", "no"], ["B900", "2026-08-14", "BB+", "negative", "yes"]]
    market = [["B900", "2026-06-30", 20, 100, 250], ["B900", "2026-09-30", 35, 80, 400]]
    events = [["B900", "2026-08-20", "delayed_filing", 21, "medium", "21 days late"]]
    body = post(client, workbook(GOOD_B, GOOD_F, ratings=ratings, market=market, events=events), "?assess=false").get_json()
    assert (body["ratings_saved"], body["market_rows_saved"], body["events_saved"]) == (2, 2, 1)
    rows = db.session.execute(db.select(CreditRating).order_by(CreditRating.action_date)).scalars().all()
    assert [(r.rating_notch, r.action_type, r.watch) for r in rows] == [(7, "assigned", None), (11, "downgrade", "watch_negative")]
    assert db.session.scalar(db.select(db.func.count()).select_from(BorrowerMarketData)) == 2
    assert db.session.scalar(db.select(db.func.count()).select_from(Instrument)) == 1
    spreads = db.session.execute(db.select(InstrumentMarketData.spread_bps).order_by(InstrumentMarketData.as_of_date)).scalars().all()
    assert [float(x) for x in spreads] == [250, 400]
    # sending the same sheets again updates rather than duplicates
    again = post(client, workbook(GOOD_B, GOOD_F, ratings=ratings, market=[["B900", "2026-09-30", 40, 80, 450]], events=events), "?assess=false").get_json()
    assert again["ok"] and db.session.scalar(db.select(db.func.count()).select_from(CreditRating)) == 2
    assert db.session.scalar(db.select(db.func.count()).select_from(BorrowerEvent)) == 1
    assert float(db.session.execute(db.select(InstrumentMarketData.spread_bps).where(InstrumentMarketData.as_of_date == date(2026, 9, 30))).scalar()) == 450


def test_signal_sheet_problems_are_reported(client):
    res = post(client, workbook(
        GOOD_B, GOOD_F,
        ratings=[["B900", "2026-08-14", "XYZ", "sideways", "maybe"]],
        market=[["B900", "2026-09-30", 150, -5, "x"]],
        events=[["B900", "2026-08-20", "insolvency_filing", None, "huge", None], ["B900", "2026-08-21", "delayed_filing", 2.5, None, None]]))
    body = res.get_json()
    assert res.status_code == 422
    text = " | ".join(f'{e["sheet"]} r{e["row"]}: {e["message"]}' for e in body["errors"])
    for expected in ["rating 'XYZ' must be one of", "outlook 'sideways' must be one of", "watch_negative 'maybe' must be yes or no",
                     "promoter_pledged_pct cannot be more than 100", "equity_price cannot be negative",
                     "bond_spread_bps 'x' is not a number", "event_type 'insolvency_filing' must be one of", "severity 'huge' must be one of",
                     "days_late must be a whole number"]:
        assert expected in text, expected
    assert db.session.scalar(db.select(db.func.count()).select_from(CreditRating)) == 0


def test_borrower_without_signals_gets_a_warning(client):
    body = post(client, workbook(GOOD_B, GOOD_F), "?assess=false").get_json()
    assert any("no ratings, market data or events" in w for w in body["warnings"])


def test_signal_row_for_unknown_borrower_is_rejected(client):
    res = post(client, workbook(GOOD_B, GOOD_F, ratings=[["B777", "2026-08-14", "A", None, None]]), "?assess=false")
    assert res.status_code == 422 and "B777 is not on the Borrowers sheet" in res.get_json()["errors"][0]["message"]
