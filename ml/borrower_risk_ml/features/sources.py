"""Load every source table the feature code needs, as DataFrames with ns datetimes."""

import pandas as pd

from borrower_risk_ml.data import extract

SOURCE_LOADERS = {
    "borrowers": extract.load_borrowers,
    "financials": extract.load_financials,
    "market": extract.load_market_data,
    "ratings": extract.load_ratings,
    "instruments": extract.load_instruments,
    "inst_market": extract.load_spreads,
    "events": extract.load_borrower_events,
    "sector": extract.load_sector_metrics,
}


def load_sources(engine) -> dict[str, pd.DataFrame]:
    return {name: loader(engine) for name, loader in SOURCE_LOADERS.items()}


def available_as_of(sources: dict[str, pd.DataFrame], as_of: pd.Timestamp) -> dict[str, pd.DataFrame]:
    """Sources restricted to what was known on `as_of` (used by the leakage check)."""
    out = dict(sources)
    for name in ["financials", "market", "ratings", "inst_market", "events", "sector"]:
        out[name] = sources[name][sources[name]["available_date"] <= as_of]
    out["instruments"] = sources["instruments"][sources["instruments"]["issue_date"] <= as_of]
    return out
