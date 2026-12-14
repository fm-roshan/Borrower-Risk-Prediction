"""Expert/rule-based risk score and thresholds (see configs/scorecard.yaml), plan day 7."""

import numpy as np
import pandas as pd


def severity(values: pd.Series, spec: dict) -> pd.Series:
    """0 (no concern) to 1 (red flag), NaN where the value is unknown."""
    if spec.get("flag"):
        return (values > 0).astype(float).where(values.notna())
    return ((values - spec["good"]) / (spec["bad"] - spec["good"])).clip(0, 1)


def risk_band(scores: pd.Series, bands: list[dict]) -> pd.Series:
    """Band name for each score; a band starts at its `from` value."""
    ordered = sorted(bands, key=lambda b: b["from"])
    edges = [b["from"] for b in ordered] + [np.inf]
    return pd.cut(scores, bins=edges, labels=[b["name"] for b in ordered], right=False).astype(object)


def score(features: pd.DataFrame, weights: dict[str, float], config: dict) -> pd.DataFrame:
    """Score every row of `features`.

    Returns total_score (0-100, higher is riskier), risk_band and factor_scores (points per factor, as dicts).
    Unknown factors (NaN) are skipped and the remaining weights are renormalised.
    """
    codes = [c for c in config["factors"] if c in features.columns and c in weights]
    sev = pd.DataFrame({c: severity(features[c], config["factors"][c]) for c in codes})
    w = pd.Series({c: float(weights[c]) for c in codes})
    points = sev.mul(w, axis=1)
    available = sev.notna().mul(w, axis=1).sum(axis=1)
    total = (points.sum(axis=1) / available.replace(0, np.nan) * 100).round(2)
    factor_scores = [{c: round(float(v), 2) for c, v in row.items() if pd.notna(v)} for _, row in points.iterrows()]
    return pd.DataFrame(
        {"total_score": total, "risk_band": risk_band(total, config["bands"]), "factor_scores": factor_scores},
        index=features.index,
    )
