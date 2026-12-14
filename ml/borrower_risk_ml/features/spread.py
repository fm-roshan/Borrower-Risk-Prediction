"""Spread and instrument features, aggregated over the borrower's instruments outstanding on the snapshot date."""

import numpy as np
import pandas as pd

from borrower_risk_ml.features._util import asof, to_float

MARKET_COLS = ["spread_bps", "spread_change", "collateral_cover", "modified_duration", "trading_days_per_month", "bid_ask_bps"]
COLUMNS = ["spread_over_gsec", "spread_change_1m", "collateral_cover", "modified_duration", "residual_maturity",
           "trading_frequency", "bid_ask_spread", "call_put_option", "seniority_security"]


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

    pairs["residual_maturity"] = (pairs["maturity_date"] - pairs["as_of_date"]).dt.days / 365.25
    pairs["call_put_option"] = ((pairs["call_date"] > pairs["as_of_date"]) | (pairs["put_date"] > pairs["as_of_date"])).astype(float)
    pairs["seniority_security"] = ((pairs["seniority"] == "senior") & pairs["is_secured"]).astype(float)
    pairs["collateral_cover"] = to_float(pairs["collateral_cover"])

    agg = pairs.groupby("row").agg(
        spread_over_gsec=("spread_bps", "max"),
        spread_change_1m=("spread_change", "max"),
        collateral_cover=("collateral_cover", "min"),
        modified_duration=("modified_duration", "max"),
        residual_maturity=("residual_maturity", "min"),
        trading_frequency=("trading_days_per_month", "min"),
        bid_ask_spread=("bid_ask_bps", "max"),
        call_put_option=("call_put_option", "max"),
        seniority_security=("seniority_security", "mean"),
    )
    out = agg.reindex(range(len(sn)))
    out.index = sn.index
    return out[COLUMNS].astype(float)
