
"""Financial ratio features using point-in-time financial records."""

import pandas as pd

from borrower_risk_ml.snapshots.point_in_time import (
    as_of_join,
    assert_point_in_time,
)


FINANCIAL_FEATURES = [
    "debt_to_ebitda",
    "interest_coverage",
    "st_debt_to_cash",
    "cfo_to_ebitda_pct",
    "related_party_pct_revenue",
    "ebitda_margin_pct",
    "revenue_growth_yoy_pct",
    "auditor_qualified_opinion",
    "gross_npa_pct",
    "capital_adequacy_pct",
    "alm_gap_1y_pct",
    "st_wholesale_funding_pct",
]


def build(snapshots: pd.DataFrame, **sources: pd.DataFrame) -> pd.DataFrame:
    """Build financial features available as of each borrower snapshot."""

    required_snapshot_columns = {"borrower_id", "as_of_date"}
    missing_snapshot_columns = required_snapshot_columns - set(snapshots.columns)

    if missing_snapshot_columns:
        raise ValueError(
            f"Snapshots missing required columns: {sorted(missing_snapshot_columns)}"
        )

    financials = sources.get("financials")

    if financials is None:
        raise ValueError("Financial records must be provided as sources['financials'].")

    required_financial_columns = {
        "borrower_id",
        "available_date",
    }
    missing_financial_columns = required_financial_columns - set(financials.columns)

    if missing_financial_columns:
        raise ValueError(
            f"Financial records missing required columns: {sorted(missing_financial_columns)}"
        )

    # Join only information that was available on or before the snapshot date.
    joined = as_of_join(snapshots, financials)

    # Confirm that no future financial information entered the result.
    assert_point_in_time(joined)

    feature_columns = [
        column for column in FINANCIAL_FEATURES
        if column in joined.columns
    ]

    return joined[["borrower_id", "as_of_date"] + feature_columns].copy()
