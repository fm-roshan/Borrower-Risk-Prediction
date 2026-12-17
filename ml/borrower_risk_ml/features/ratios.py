"""Derive the financial ratios from reported figures (quarter by quarter, per borrower).

Raw statements go in the database; this is the one place where they become ratios, so a ratio can be audited
and changed without touching stored data. Each output row keeps the available_date of its own quarter and only
looks at that quarter and earlier ones, so the ratios are point-in-time safe.

Conventions:
- Flows (EBITDA, EBIT, interest, operating cash flow) use the trailing four quarters. With fewer than four
  quarters of history the quarters available are scaled up to a year. Balance-sheet items use the quarter end.
- A ratio is blank (not zero) when its denominator is missing or not positive, e.g. debt / negative EBITDA.
- Revenue growth compares a quarter with the same quarter a year earlier; blank until a year of history exists.
"""

import numpy as np
import pandas as pd

RAW_FLOWS = ["ebitda", "ebit", "interest_expense", "cfo"]
RATIO_COLUMNS = [
    "debt_to_ebitda", "interest_coverage", "st_debt_to_cash", "cfo_to_ebitda_pct", "related_party_pct_revenue",
    "ebitda_margin_pct", "revenue_growth_yoy_pct", "gross_npa_pct", "capital_adequacy_pct", "alm_gap_1y_pct",
    "st_wholesale_funding_pct",
]
RAW_COLUMNS = [
    "revenue", "ebitda", "ebit", "interest_expense", "cfo", "total_debt", "short_term_debt", "cash",
    "related_party_revenue", "gross_advances", "gross_npa_amount", "capital_funds", "risk_weighted_assets",
    "total_assets", "alm_gap_1y_amount", "st_wholesale_borrowings", "total_borrowings",
]


def _div(num: pd.Series, den: pd.Series, scale: float = 1.0) -> pd.Series:
    """num / den * scale, blank where either is missing or the denominator is not positive."""
    return (num / den.where(den > 0)) * scale


def ttm(df: pd.DataFrame, col: str) -> pd.Series:
    """Trailing four quarters of `col` per borrower, scaled up to a year when fewer quarters exist."""
    g = df.groupby("borrower_id")[col]
    total = g.rolling(4, min_periods=1).sum().reset_index(level=0, drop=True)
    n = g.rolling(4, min_periods=1).count().reset_index(level=0, drop=True)
    return (total * 4 / n.where(n > 0)).reindex(df.index)


def derive(raw: pd.DataFrame) -> pd.DataFrame:
    """Raw statements (one row per borrower per quarter) to the ratio table the feature code reads.

    Input needs borrower_id, period_end_date, available_date and the RAW_COLUMNS (missing ones are treated as blank).
    Output: borrower_id, period_end_date, available_date, auditor_qualified_opinion and RATIO_COLUMNS.
    """
    keep = ["borrower_id", "period_end_date", "available_date", "auditor_qualified_opinion", *RATIO_COLUMNS]
    if raw.empty:
        return pd.DataFrame({c: pd.Series(dtype="float64") for c in keep}).astype(
            {"borrower_id": "int64", "period_end_date": "datetime64[ns]", "available_date": "datetime64[ns]"}
        )
    df = raw.sort_values(["borrower_id", "period_end_date"]).reset_index(drop=True).copy()
    for c in RAW_COLUMNS:
        df[c] = pd.to_numeric(df[c], errors="coerce").astype(float) if c in df else np.nan
    if "auditor_qualified_opinion" not in df:
        df["auditor_qualified_opinion"] = None

    t = {c: ttm(df, c) for c in RAW_FLOWS}
    year_ago = df.groupby("borrower_id")["revenue"].shift(4)
    gap_days = (df["period_end_date"] - df.groupby("borrower_id")["period_end_date"].shift(4)).dt.days
    year_ago = year_ago.where(gap_days.between(350, 380))  # only a true same-quarter-last-year comparison

    out = df[["borrower_id", "period_end_date", "available_date", "auditor_qualified_opinion"]].copy()
    out["debt_to_ebitda"] = _div(df["total_debt"], t["ebitda"])
    out["interest_coverage"] = _div(t["ebit"], t["interest_expense"])
    out["st_debt_to_cash"] = _div(df["short_term_debt"], df["cash"])
    out["cfo_to_ebitda_pct"] = _div(t["cfo"], t["ebitda"], 100)
    out["related_party_pct_revenue"] = _div(df["related_party_revenue"], df["revenue"], 100)
    out["ebitda_margin_pct"] = _div(df["ebitda"], df["revenue"], 100)
    out["revenue_growth_yoy_pct"] = (_div(df["revenue"], year_ago) - 1) * 100
    out["gross_npa_pct"] = _div(df["gross_npa_amount"], df["gross_advances"], 100)
    out["capital_adequacy_pct"] = _div(df["capital_funds"], df["risk_weighted_assets"], 100)
    out["alm_gap_1y_pct"] = _div(df["alm_gap_1y_amount"], df["total_assets"], 100)
    out["st_wholesale_funding_pct"] = _div(df["st_wholesale_borrowings"], df["total_borrowings"], 100)
    out[RATIO_COLUMNS] = out[RATIO_COLUMNS].replace([np.inf, -np.inf], np.nan)
    return out
