"""One-off: build raw financial statements for the sample borrowers from their stored ratios.

The sample data was first loaded as ratios only. Real companies report raw figures, so this works backwards: it
picks a plausible revenue scale per borrower and derives revenue, EBITDA, debt, cash, NPA amounts and so on, so
that features.ratios.derive() gives (approximately) the ratios the sample data had. The numbers are synthetic.

    python -m borrower_risk_ml.data.backfill_raw_financials            # only if financial_statements is empty
    python -m borrower_risk_ml.data.backfill_raw_financials --replace  # wipe and rebuild
"""

import argparse

import numpy as np
import pandas as pd
from sqlalchemy import text

from borrower_risk_ml.data.db import get_engine
from borrower_risk_ml.features import ratios


def _scale(borrower_id: int) -> float:
    return 300 + (borrower_id * 97) % 2700  # quarterly revenue, INR crore


def build_raw(ratio_rows: pd.DataFrame, borrowers: pd.DataFrame) -> pd.DataFrame:
    lender = dict(zip(borrowers["id"], borrowers["is_lender"]))
    parts = []
    for bid, g in ratio_rows.sort_values("period_end_date").groupby("borrower_id"):
        g = g.reset_index(drop=True)
        n, base = len(g), _scale(bid)
        rev = np.zeros(n)
        for i in range(n):
            growth = g.loc[i, "revenue_growth_yoy_pct"]
            if i < 4:
                rev[i] = base * (1 + 0.02 * ((i + bid) % 4))  # first year: a mild seasonal pattern
            else:
                rev[i] = rev[i - 4] * (1 + (growth if pd.notna(growth) else 5.0) / 100)
        margin = g["ebitda_margin_pct"] / 100  # blank stays blank: no EBITDA reported
        df = pd.DataFrame({"borrower_id": bid, "period_end_date": g["period_end_date"], "available_date": g["available_date"]})
        df["revenue"] = rev
        df["ebitda"] = rev * margin
        df["ebit"] = df["ebitda"] * 0.8  # depreciation and amortisation about 20% of EBITDA
        ttm_ebitda = ratios.ttm(df, "ebitda")
        ttm_ebit = ratios.ttm(df, "ebit")
        df["total_debt"] = g["debt_to_ebitda"] * ttm_ebitda
        df["interest_expense"] = (ttm_ebit / g["interest_coverage"]) / 4
        df["cfo"] = (g["cfo_to_ebitda_pct"] / 100 * ttm_ebitda) / 4
        df["cash"] = rev * 0.3
        df["short_term_debt"] = g["st_debt_to_cash"] * df["cash"]
        df["related_party_revenue"] = g["related_party_pct_revenue"] / 100 * rev
        df["auditor_qualified_opinion"] = g["auditor_qualified_opinion"]
        if lender[bid]:
            assets = base * 20
            df["total_assets"] = assets
            df["gross_advances"] = assets * 0.65
            df["gross_npa_amount"] = g["gross_npa_pct"] / 100 * df["gross_advances"]
            df["risk_weighted_assets"] = assets * 0.70
            df["capital_funds"] = g["capital_adequacy_pct"] / 100 * df["risk_weighted_assets"]
            df["alm_gap_1y_amount"] = g["alm_gap_1y_pct"] / 100 * assets
            df["total_borrowings"] = assets * 0.75
            df["st_wholesale_borrowings"] = g["st_wholesale_funding_pct"] / 100 * df["total_borrowings"]
        parts.append(df)
    out = pd.concat(parts, ignore_index=True)
    for c in ratios.RAW_COLUMNS:
        if c not in out:
            out[c] = np.nan
    out[ratios.RAW_COLUMNS] = out[ratios.RAW_COLUMNS].astype(float).round(2)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--replace", action="store_true")
    replace = ap.parse_args().replace
    engine = get_engine()
    with engine.begin() as con:
        existing = con.execute(text("SELECT count(*) FROM financial_statements")).scalar()
        if existing and not replace:
            print(f"financial_statements already has {existing} rows; use --replace to rebuild")
            return
        if existing:
            con.execute(text("DELETE FROM financial_statements"))
        old = pd.read_sql(text("SELECT * FROM borrower_financials"), con)
        borrowers = pd.read_sql(text("SELECT id, is_lender FROM borrowers"), con)
        old["period_end_date"] = pd.to_datetime(old["period_end_date"])
        old["available_date"] = pd.to_datetime(old["available_date"])
        raw = build_raw(old.astype({c: float for c in ratios.RATIO_COLUMNS}), borrowers)
        raw["period_end_date"] = raw["period_end_date"].dt.date
        raw["available_date"] = raw["available_date"].dt.date
        raw = raw.astype(object).where(raw.notna(), None)
        raw.to_sql("financial_statements", con, if_exists="append", index=False, method="multi", chunksize=200)
    print(f"wrote {len(raw)} rows to financial_statements")


if __name__ == "__main__":
    main()
