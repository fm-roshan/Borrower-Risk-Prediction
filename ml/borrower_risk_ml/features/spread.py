"""Bond spread features: the widest spread over government bonds among the borrower's bonds outstanding, and how it moved."""

import pandas as pd

from borrower_risk_ml.features._util import asof

MARKET_COLS = ["spread_bps", "spread_change"]
COLUMNS = ["spread_over_gsec", "spread_change_1m"]


def build(sn: pd.DataFrame, src: dict[str, pd.DataFrame]) -> pd.DataFrame:
    inst = src["instruments"]
    pairs = (
        sn[["borrower_id", "as_of_date"]].reset_index().rename(columns={"index": "row"})
        .merge(inst, on="borrower_id", how="inner")
    )
    pairs = pairs[(pairs["issue_date"] <= pairs["as_of_date"]) & (pairs["maturity_date"] > pairs["as_of_date"])]
    pairs = pairs.reset_index(drop=True)

    im = src["inst_market"].sort_values(["instrument_id", "as_of_date"]).copy()
    # change against the instrument's previous observation (the sample data has one a quarter)
    im["spread_change"] = im["spread_bps"] - im.groupby("instrument_id")["spread_bps"].shift(1)
    pairs = pd.concat([pairs, asof(pairs, im, MARKET_COLS, by="instrument_id")], axis=1)

    agg = pairs.groupby("row").agg(spread_over_gsec=("spread_bps", "max"), spread_change_1m=("spread_change", "max"))
    out = agg.reindex(range(len(sn)))
    out.index = sn.index
    return out[COLUMNS].astype(float)
