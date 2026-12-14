"""Missing-data flags: 1 when the underlying value is not known on the snapshot date."""

import pandas as pd

# Features whose absence is informative. Lender-only and non-lender-only ratios are included on purpose.
FLAGGED = ["debt_to_ebitda", "interest_coverage", "st_debt_to_cash", "cfo_to_ebitda", "gross_npa", "capital_adequacy",
           "alm_gap_1y", "st_wholesale_funding", "ebitda_margin_trend", "equity_drawdown_3m", "rating_change_12m",
           "spread_over_gsec", "collateral_cover", "news_sentiment", "promoter_pledged"]
COLUMNS = [f"{f}_missing" for f in FLAGGED]


def build(features: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({f"{f}_missing": features[f].isna().astype(float) for f in FLAGGED}, index=features.index)
