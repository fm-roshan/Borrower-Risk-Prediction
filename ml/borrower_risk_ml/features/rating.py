"""Rating features: the latest rating known on the snapshot date and how it moved over 12 months."""

import numpy as np
import pandas as pd

from borrower_risk_ml.features._util import asof

COLUMNS = ["credit_rating", "rating_outlook_negative", "rating_change_12m", "rating_rationale_tone"]


def build(sn: pd.DataFrame, src: dict[str, pd.DataFrame]) -> pd.DataFrame:
    r = src["ratings"].sort_values("available_date")
    now = asof(sn, r, ["rating_notch", "outlook", "watch", "rationale_tone_score"])

    # Rating a year earlier; with a shorter history, the borrower's first rating. Negative change = downgrade.
    year_ago = asof(sn.assign(as_of_date=sn["as_of_date"] - pd.Timedelta(days=365)), r, ["rating_notch"])["rating_notch"]
    first = sn["borrower_id"].map(r.groupby("borrower_id")["rating_notch"].first())
    baseline = year_ago.fillna(first.reset_index(drop=True))

    out = pd.DataFrame(index=sn.index)
    out["credit_rating"] = now["rating_notch"].astype(float)
    negative = (now["outlook"] == "negative") | (now["watch"] == "watch_negative")
    out["rating_outlook_negative"] = negative.astype(float).where(now["rating_notch"].notna(), np.nan)
    out["rating_change_12m"] = (baseline - now["rating_notch"]).astype(float)
    out["rating_rationale_tone"] = now["rationale_tone_score"].astype(float)
    return out[COLUMNS]
