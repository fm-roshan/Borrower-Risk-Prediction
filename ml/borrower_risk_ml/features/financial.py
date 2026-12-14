"""Financial features: the latest results published on or before the snapshot date (plan day 5)."""

import pandas as pd

from borrower_risk_ml.features._util import asof, to_float

RENAME = {
    "cfo_to_ebitda_pct": "cfo_to_ebitda",
    "revenue_growth_yoy_pct": "revenue_growth_yoy",
    "gross_npa_pct": "gross_npa",
    "capital_adequacy_pct": "capital_adequacy",
    "alm_gap_1y_pct": "alm_gap_1y",
    "st_wholesale_funding_pct": "st_wholesale_funding",
}
FIN_COLS = ["debt_to_ebitda", "interest_coverage", "st_debt_to_cash", "cfo_to_ebitda_pct", "related_party_pct_revenue",
            "revenue_growth_yoy_pct", "gross_npa_pct", "capital_adequacy_pct", "alm_gap_1y_pct", "st_wholesale_funding_pct"]
COLUMNS = ["is_lender", "debt_to_ebitda", "interest_coverage", "st_debt_to_cash", "cfo_to_ebitda",
           "related_party_pct_revenue", "revenue_growth_yoy", "gross_npa", "capital_adequacy", "alm_gap_1y",
           "st_wholesale_funding", "promoter_pledged"]


def build(sn: pd.DataFrame, src: dict[str, pd.DataFrame]) -> pd.DataFrame:
    out = asof(sn, src["financials"], FIN_COLS).rename(columns=RENAME)
    out["promoter_pledged"] = asof(sn, src["market"], ["promoter_pledged_pct"])["promoter_pledged_pct"]
    out.insert(0, "is_lender", to_float(sn["is_lender"]))
    return out[COLUMNS].astype(float)
