"""Sector context: how the borrower's sector has been doing."""

import pandas as pd

from borrower_risk_ml.features._util import asof

SECTOR_COLUMNS = ["sector_default_rate"]


def build_sector(sn: pd.DataFrame, src: dict[str, pd.DataFrame]) -> pd.DataFrame:
    s = asof(sn, src["sector"], ["default_rate_trailing_pct"], by="sector_id")
    out = pd.DataFrame(index=sn.index)
    out["sector_default_rate"] = s["default_rate_trailing_pct"].astype(float)
    return out[SECTOR_COLUMNS]
