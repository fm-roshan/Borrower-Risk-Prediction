"""Trend features: change in a value across observations known on the snapshot date."""

import numpy as np
import pandas as pd

from borrower_risk_ml.features._util import asof

COLUMNS = ["ebitda_margin_trend", "equity_drawdown_3m"]


def build(sn: pd.DataFrame, src: dict[str, pd.DataFrame]) -> pd.DataFrame:
    # EBITDA margin: latest quarter minus the quarter four back (a year); with a shorter history, minus the first one.
    fin = src["financials"].sort_values(["borrower_id", "period_end_date"]).copy()
    g = fin.groupby("borrower_id")["ebitda_margin_pct"]
    prior = g.shift(4)
    prior = prior.where(prior.notna(), g.transform("first"))
    fin["ebitda_margin_trend"] = fin["ebitda_margin_pct"] - prior
    fin.loc[g.cumcount() == 0, "ebitda_margin_trend"] = np.nan  # the first quarter has nothing to compare with

    # Equity: change against the previous observation (the sample data has one price a quarter).
    mk = src["market"].sort_values(["borrower_id", "as_of_date"]).copy()
    mk["equity_drawdown_3m"] = mk["equity_price"] / mk.groupby("borrower_id")["equity_price"].shift(1) - 1

    out = pd.concat(
        [asof(sn, fin, ["ebitda_margin_trend"]), asof(sn, mk, ["equity_drawdown_3m"])], axis=1
    )
    return out[COLUMNS].astype(float)
