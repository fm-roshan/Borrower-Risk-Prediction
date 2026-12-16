"""Assemble the full feature matrix for a set of snapshots and stamp it with FEATURE_VERSION (plan day 5)."""

import pandas as pd

from borrower_risk_ml.features import context, events, financial, rating, spread, trend

FEATURE_VERSION = "v3"

GROUPS: dict[str, list[str]] = {
    "financial": financial.COLUMNS,
    "trend": trend.COLUMNS,
    "rating": rating.COLUMNS,
    "spread": spread.COLUMNS,
    "events": events.COLUMNS,
    "sector": context.SECTOR_COLUMNS,
}
ALL_COLUMNS = [c for cols in GROUPS.values() for c in cols]


def model_columns() -> list[str]:
    """Feature columns a model is trained on: all of them."""
    return list(ALL_COLUMNS)


def build_features(snapshots: pd.DataFrame, sources: dict[str, pd.DataFrame], windows: dict | None = None) -> pd.DataFrame:
    """One row per snapshot (index = snapshot_id), columns = ALL_COLUMNS, all float, NaN where unknown.

    `snapshots` needs snapshot_id, borrower_id, as_of_date. Every join uses available_date <= as_of_date.
    """
    sn = snapshots[["snapshot_id", "borrower_id", "as_of_date"]].merge(
        sources["borrowers"][["borrower_id", "is_lender", "sector_id"]], on="borrower_id", how="left"
    ).reset_index(drop=True)
    sn["as_of_date"] = sn["as_of_date"].astype("datetime64[ns]")

    base = pd.concat(
        [
            financial.build(sn, sources),
            trend.build(sn, sources),
            rating.build(sn, sources),
            spread.build(sn, sources),
            events.build(sn, sources, windows),
            context.build_sector(sn, sources),
        ],
        axis=1,
    )
    out = base[ALL_COLUMNS]
    out.index = pd.Index(sn["snapshot_id"].to_numpy(), name="snapshot_id")
    return out
