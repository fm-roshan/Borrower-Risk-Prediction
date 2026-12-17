"""Ingest borrowers and their quarterly financials from an Excel workbook.

Sheets: "Borrowers" (master data) and "Financials" (one row per borrower per quarter). The whole file is
validated first; if any row is bad, nothing is written and every problem is reported with its sheet and row.
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

from app.db.models import Borrower, FinancialStatement, IssuerGroup, Sector
from app.extensions import db

MAX_ROWS = 5000

# (column, required, description, example)
BORROWER_COLUMNS = [
    ("borrower_code", True, "Unique short code for the borrower, e.g. B101", "B101"),
    ("name", True, "Borrower name", "Sunrise Steel Ltd"),
    ("sector", True, "Sector, e.g. Steel, NBFC, Real Estate", "Steel"),
    ("is_lender", False, "yes if a bank / NBFC (uses the lender-only figures), else no", "no"),
    ("country", False, "Country", "India"),
    ("issuer_group", False, "Business group the borrower belongs to", "Sunrise Group"),
]
UNIT = "Amounts in one currency unit throughout, e.g. INR crore"
FINANCIAL_COLUMNS = [
    ("borrower_code", True, "Must match a code on the Borrowers sheet or an existing borrower", "B101"),
    ("period_end_date", True, "Quarter end the figures are for (YYYY-MM-DD)", "2026-09-30"),
    ("available_date", True, "Date the results were published or filed. Must not be before period_end_date", "2026-11-14"),
    ("revenue", False, "Revenue for the quarter", 1200),
    ("ebitda", False, "EBITDA for the quarter (earnings before interest, tax, depreciation and amortisation)", 230),
    ("ebit", False, "EBIT for the quarter (earnings before interest and tax)", 185),
    ("interest_expense", False, "Interest expense for the quarter", 52),
    ("cfo", False, "Cash flow from operations for the quarter", 190),
    ("total_debt", False, "Total debt at quarter end. Leave blank for banks / NBFCs", 3100),
    ("short_term_debt", False, "Debt due within 12 months, at quarter end", 420),
    ("cash", False, "Cash and cash equivalents at quarter end", 380),
    ("auditor_qualified_opinion", False, "yes if the auditor qualified the opinion, else no", "no"),
    ("gross_advances", False, "Banks / NBFCs only: gross loans and advances at quarter end", 9000),
    ("gross_npa_amount", False, "Banks / NBFCs only: gross non-performing assets", 190),
    ("capital_funds", False, "Banks / NBFCs only: Tier 1 + Tier 2 capital", 1100),
    ("risk_weighted_assets", False, "Banks / NBFCs only: risk-weighted assets", 6700),
    ("total_assets", False, "Banks / NBFCs only: total assets", 14000),
    ("alm_gap_1y_amount", False, "Banks / NBFCs only: assets minus liabilities maturing within 1 year (negative = shortfall)", -480),
    ("st_wholesale_borrowings", False, "Banks / NBFCs only: short-term wholesale borrowings", 2400),
    ("total_borrowings", False, "Banks / NBFCs only: total borrowings", 10500),
]
NON_NEGATIVE = {"revenue", "interest_expense", "total_debt", "short_term_debt", "cash",
                "gross_advances", "gross_npa_amount", "capital_funds", "risk_weighted_assets", "total_assets",
                "st_wholesale_borrowings", "total_borrowings"}  # EBITDA, EBIT, cash flow and the ALM gap can be negative
NUMERIC = [c for c, *_ in FINANCIAL_COLUMNS[3:] if c != "auditor_qualified_opinion"]
# (smaller, larger): the first can never exceed the second
CAPS = [("short_term_debt", "total_debt"), ("gross_npa_amount", "gross_advances"),
        ("st_wholesale_borrowings", "total_borrowings")]
YES = {"yes", "y", "true", "1"}
NO = {"no", "n", "false", "0"}

HEADER_FILL = PatternFill("solid", fgColor="1F3A5F")
REQUIRED_FILL = PatternFill("solid", fgColor="B42318")


@dataclass
class Report:
    errors: list[dict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def error(self, sheet: str, row: int | None, message: str) -> None:
        self.errors.append({"sheet": sheet, "row": row, "message": message})


# ---------------------------------------------------------------- template

def build_template() -> bytes:
    """The Excel file clients fill in: instructions, Borrowers and Financials sheets with example rows."""
    wb = Workbook()
    info = wb.active
    info.title = "Instructions"
    lines = [
        ("How to use this template", True),
        ("1. Fill the Borrowers sheet: one row per borrower. Skip it if the borrowers already exist.", False),
        ("2. Fill the Financials sheet: one row per borrower per quarter. At least one quarter is needed to assess a borrower.", False),
        ("3. Delete the grey example rows, keep the header row, save as .xlsx and upload it.", False),
        ("4. Red headers are required. Leave a cell blank when the figure is not available; do not type 0 or N/A.", False),
        ("5. Dates as YYYY-MM-DD. Yes/no columns accept yes or no. " + UNIT + ".", False),
        ("   Enter the figures as reported, not ratios. Debt/EBITDA, interest coverage, margins, growth, NPA % and the other ratios are calculated for you.", False),
        ("   Flow figures (revenue, EBITDA, EBIT, interest, cash flow) are for the quarter; debt, cash and balance-sheet items are at quarter end.", False),
        ("   Revenue growth needs the same quarter a year earlier, and debt/EBITDA and interest coverage use the last four quarters, so upload at least 4-5 quarters if you can.", False),
        ("6. available_date is the day the results became public. It stops the model from using information that was not yet known.", False),
        ("7. Uploading an existing borrower_code or quarter updates it; nothing is duplicated.", False),
        ("8. If any row has a problem, nothing is saved and the upload reports each problem with its sheet and row.", False),
        ("", False),
        ("Columns", True),
    ]
    for text, bold in lines:
        info.append([text])
        info.cell(info.max_row, 1).font = Font(bold=bold, size=13 if bold else 11)
    for sheet, cols in (("Borrowers", BORROWER_COLUMNS), ("Financials", FINANCIAL_COLUMNS)):
        info.append([])
        info.append([f"{sheet} sheet"])
        info.cell(info.max_row, 1).font = Font(bold=True)
        for col, required, desc, _ in cols:
            info.append([f"{col}{'  (required)' if required else ''}: {desc}"])
    info.column_dimensions["A"].width = 120

    for title, cols in (("Borrowers", BORROWER_COLUMNS), ("Financials", FINANCIAL_COLUMNS)):
        ws = wb.create_sheet(title)
        ws.append([c for c, *_ in cols])
        ws.append([ex for *_, ex in cols])
        for i, (name, required, desc, _) in enumerate(cols, start=1):
            cell = ws.cell(1, i)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = REQUIRED_FILL if required else HEADER_FILL
            cell.alignment = Alignment(horizontal="center")
            ws.cell(2, i).font = Font(italic=True, color="888888")
            ws.column_dimensions[cell.column_letter].width = max(16, len(name) + 4)
        ws.freeze_panes = "A2"
        yesno = DataValidation(type="list", formula1='"yes,no"', allow_blank=True)
        ws.add_data_validation(yesno)
        for i, (name, *_) in enumerate(cols, start=1):
            letter = ws.cell(1, i).column_letter
            if name in ("is_lender", "auditor_qualified_opinion"):
                yesno.add(f"{letter}2:{letter}1000")
            if name in ("period_end_date", "available_date"):
                for r in range(2, 1001):
                    ws.cell(r, i).number_format = "yyyy-mm-dd"
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


# ---------------------------------------------------------------- parsing

def _blank(v) -> bool:
    return v is None or (isinstance(v, float) and pd.isna(v)) or (isinstance(v, str) and not v.strip())


def _read_sheet(book: pd.ExcelFile, name: str, cols, report: Report, required_sheet: bool):
    if name not in book.sheet_names:
        if required_sheet:
            report.error(name, None, f'Sheet "{name}" is missing. Download the template and use it as is.')
        return None
    df = pd.read_excel(book, sheet_name=name, dtype=object)
    df.columns = [str(c).strip().lower() for c in df.columns]
    missing = [c for c, req, *_ in cols if req and c not in df.columns]
    if missing:
        report.error(name, 1, "Missing column(s): " + ", ".join(missing))
        return None
    known = [c for c, *_ in cols]
    extra = [c for c in df.columns if c not in known]
    if extra:
        report.warnings.append(f'{name}: ignored unknown column(s): {", ".join(extra)}')
    df = df[[c for c in known if c in df.columns]]
    df = df[~df.apply(lambda r: all(_blank(v) for v in r), axis=1)]  # drop empty rows
    if len(df) > MAX_ROWS:
        report.error(name, None, f"Too many rows ({len(df)}); the limit is {MAX_ROWS} per sheet.")
        return None
    df["_row"] = df.index + 2  # Excel row number: header is row 1
    return df


def _date(v, sheet, row, col, report) -> date | None:
    if _blank(v):
        report.error(sheet, row, f"{col} is required")
        return None
    try:
        return pd.to_datetime(v).date() if not isinstance(v, (datetime, date)) else pd.Timestamp(v).date()
    except (ValueError, TypeError):
        report.error(sheet, row, f"{col} '{v}' is not a valid date (use YYYY-MM-DD)")
        return None


def _bool(v, sheet, row, col, report) -> bool | None:
    if _blank(v):
        return None
    s = str(v).strip().lower()
    if s in YES:
        return True
    if s in NO:
        return False
    report.error(sheet, row, f"{col} '{v}' must be yes or no")
    return None


def _decimal(v, sheet, row, col, report) -> Decimal | None:
    if _blank(v):
        return None
    try:
        d = Decimal(str(v).strip().replace(",", ""))
        if not d.is_finite():
            raise InvalidOperation
        return d
    except InvalidOperation:
        report.error(sheet, row, f"{col} '{v}' is not a number")
        return None


def parse_workbook(content: bytes) -> tuple[list[dict], list[dict], Report]:
    """Validate the workbook; returns (borrower rows, financial rows, report). Nothing touches the database."""
    report = Report()
    try:
        book = pd.ExcelFile(io.BytesIO(content), engine="openpyxl")
    except Exception:  # noqa: BLE001 - any unreadable upload is a user error
        report.error("file", None, "Could not read the file. Upload an .xlsx workbook based on the template.")
        return [], [], report

    bdf = _read_sheet(book, "Borrowers", BORROWER_COLUMNS, report, required_sheet=False)
    fdf = _read_sheet(book, "Financials", FINANCIAL_COLUMNS, report, required_sheet=True)

    borrowers, seen = [], {}
    if bdf is not None:
        for r in bdf.to_dict("records"):
            row = r["_row"]
            code = str(r["borrower_code"]).strip() if not _blank(r["borrower_code"]) else None
            if not code:
                report.error("Borrowers", row, "borrower_code is required")
                continue
            if code in seen:
                report.error("Borrowers", row, f"borrower_code {code} is repeated (first on row {seen[code]})")
                continue
            seen[code] = row
            for col in ("name", "sector"):
                if _blank(r[col]):
                    report.error("Borrowers", row, f"{col} is required")
            borrowers.append({
                "code": code, "name": None if _blank(r["name"]) else str(r["name"]).strip(),
                "sector": None if _blank(r["sector"]) else str(r["sector"]).strip(),
                "is_lender": _bool(r.get("is_lender"), "Borrowers", row, "is_lender", report),
                "country": None if _blank(r.get("country")) else str(r["country"]).strip(),
                "issuer_group": None if _blank(r.get("issuer_group")) else str(r["issuer_group"]).strip(),
                "row": row,
            })

    financials, keys = [], {}
    if fdf is not None:
        for r in fdf.to_dict("records"):
            row = r["_row"]
            code = str(r["borrower_code"]).strip() if not _blank(r["borrower_code"]) else None
            if not code:
                report.error("Financials", row, "borrower_code is required")
                continue
            period = _date(r["period_end_date"], "Financials", row, "period_end_date", report)
            avail = _date(r["available_date"], "Financials", row, "available_date", report)
            if period and avail and avail < period:
                report.error("Financials", row, f"available_date {avail} is before period_end_date {period}")
            if period and (code, period) in keys:
                report.error("Financials", row, f"{code} {period} is repeated (first on row {keys[(code, period)]})")
                continue
            if period:
                keys[(code, period)] = row
            item = {"code": code, "period_end_date": period, "available_date": avail, "row": row,
                    "auditor_qualified_opinion": _bool(r.get("auditor_qualified_opinion"), "Financials", row,
                                                       "auditor_qualified_opinion", report)}
            for col in NUMERIC:
                item[col] = _decimal(r.get(col), "Financials", row, col, report)
                if item[col] is not None and col in NON_NEGATIVE and item[col] < 0:
                    report.error("Financials", row, f"{col} cannot be negative")
            for small, big in CAPS:
                if item[small] is not None and item[big] is not None and item[small] > item[big]:
                    report.error("Financials", row, f"{small} ({item[small]}) cannot be more than {big} ({item[big]})")
            financials.append(item)
    return borrowers, financials, report


# ---------------------------------------------------------------- saving

def _get_or_create(model, name: str):
    obj = db.session.execute(db.select(model).where(model.name == name)).scalars().first()
    if obj is None:
        obj = model(name=name)
        db.session.add(obj)
        db.session.flush()
    return obj


def ingest_workbook(content: bytes) -> dict:
    """Validate and save. Returns {ok, errors, warnings, summary...}; writes nothing if there are errors."""
    borrowers, financials, report = parse_workbook(content)

    # every financial row must point at a borrower in the file or already in the database
    known = set(db.session.scalars(db.select(Borrower.borrower_code)))
    in_file = {b["code"] for b in borrowers}
    if not report.errors:
        for f in financials:
            if f["code"] not in known | in_file:
                report.error("Financials", f["row"], f"borrower_code {f['code']} is not on the Borrowers sheet or in the system")
        if not financials:
            report.error("Financials", None, "No financial rows found. Add at least one quarter per borrower.")
        for b in borrowers:
            if b["code"] not in known and not any(f["code"] == b["code"] for f in financials):
                report.warnings.append(f'{b["code"]} has no financials, so it cannot be assessed yet')
    if report.errors:
        return {"ok": False, "errors": report.errors, "warnings": report.warnings}

    created = updated = fin_created = fin_updated = 0
    try:
        for b in borrowers:
            obj = db.session.execute(db.select(Borrower).where(Borrower.borrower_code == b["code"])).scalars().first()
            if obj is None:
                obj = Borrower(borrower_code=b["code"], name=b["name"], is_lender=bool(b["is_lender"]))
                db.session.add(obj)
                created += 1
            else:
                updated += 1
                obj.name = b["name"]
                if b["is_lender"] is not None:
                    obj.is_lender = b["is_lender"]
            obj.sector_id = _get_or_create(Sector, b["sector"]).id
            if b["country"]:
                obj.country = b["country"]
            if b["issuer_group"]:
                obj.issuer_group_id = _get_or_create(IssuerGroup, b["issuer_group"]).id
            db.session.flush()

        ids = dict(db.session.execute(db.select(Borrower.borrower_code, Borrower.id)).all())
        for f in financials:
            obj = db.session.execute(
                db.select(FinancialStatement).where(
                    FinancialStatement.borrower_id == ids[f["code"]],
                    FinancialStatement.period_end_date == f["period_end_date"],
                )
            ).scalars().first()
            if obj is None:
                obj = FinancialStatement(borrower_id=ids[f["code"]], period_end_date=f["period_end_date"],
                                         available_date=f["available_date"])
                db.session.add(obj)
                fin_created += 1
            else:
                fin_updated += 1
                obj.available_date = f["available_date"]
            for col in NUMERIC + ["auditor_qualified_opinion"]:
                setattr(obj, col, f[col])
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return {
        "ok": True, "errors": [], "warnings": report.warnings,
        "borrowers_created": created, "borrowers_updated": updated,
        "financial_rows_created": fin_created, "financial_rows_updated": fin_updated,
        "borrower_codes": sorted({b["code"] for b in borrowers} | {f["code"] for f in financials}),
    }
