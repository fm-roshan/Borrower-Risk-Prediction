"""Build the default_3m target for each borrower snapshot (plan day 4)."""

import pandas as pd

from borrower_risk_ml.config import PREDICTION_HORIZON_MONTHS


def build_default_3m(
    snapshots: pd.DataFrame,
    first_defaults: pd.DataFrame,
    data_end: pd.Timestamp,
    horizon_months: int = PREDICTION_HORIZON_MONTHS,
) -> pd.DataFrame:
    """Add default_date, already_in_default and default_3m to the snapshots.

    default_3m = True   if the borrower's first default falls in (as_of_date, as_of_date + horizon]
                        or already happened on/before as_of_date (see already_in_default)
    default_3m = False  if no default in that window and the whole window is observed
    default_3m = <NA>   if no default yet but the window ends after data_end (outcome not known yet)
    """
    out = snapshots.merge(first_defaults[["borrower_id", "default_date"]], on="borrower_id", how="left")
    horizon_end = out["as_of_date"] + pd.DateOffset(months=horizon_months)
    already = out["default_date"].notna() & (out["default_date"] <= out["as_of_date"])
    in_window = out["default_date"].notna() & (out["default_date"] > out["as_of_date"]) & (out["default_date"] <= horizon_end)

    label = pd.Series(pd.NA, index=out.index, dtype="boolean")
    label[already | in_window] = True
    label[~(already | in_window) & (horizon_end <= data_end)] = False
    out["already_in_default"] = already
    out["default_3m"] = label
    return out
