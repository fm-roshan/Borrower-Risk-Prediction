"""Event features: legal cases, auditor and management exits and filing delays known on the snapshot date, over trailing windows."""

import numpy as np
import pandas as pd

from borrower_risk_ml.features._util import asof, to_float, windowed

COLUMNS = ["insolvency_legal_case", "auditor_red_flag", "delayed_filing", "cfo_key_mgmt_exit"]
DEFAULT_WINDOWS = {"events_days": 365, "filing_days": 180}


def _count(sn, ev, types, days):
    w = windowed(sn, ev[ev["event_type"].isin(types)], "event_date", "available_date", days)
    return w.groupby("row").size().reindex(range(len(sn)), fill_value=0).astype(float)


def build(sn: pd.DataFrame, src: dict[str, pd.DataFrame], windows: dict | None = None) -> pd.DataFrame:
    win = {**DEFAULT_WINDOWS, **(windows or {})}
    ev = src["events"]
    out = pd.DataFrame(index=sn.index)

    out["insolvency_legal_case"] = (_count(sn, ev, ["insolvency_filing", "legal_case"], win["events_days"]) > 0).astype(float)
    resigned = _count(sn, ev, ["auditor_resignation"], win["events_days"]) > 0
    qualified = to_float(asof(sn, src["financials"], ["auditor_qualified_opinion"])["auditor_qualified_opinion"]) == 1
    out["auditor_red_flag"] = (resigned | qualified).astype(float)
    late = windowed(sn, ev[ev["event_type"] == "delayed_filing"], "event_date", "available_date", win["filing_days"])
    out["delayed_filing"] = late.groupby("row")["days_late"].max().reindex(range(len(sn))).fillna(0).astype(float)
    out["cfo_key_mgmt_exit"] = _count(sn, ev, ["cfo_exit", "key_mgmt_exit"], win["events_days"])
    return out[COLUMNS].astype(float)
