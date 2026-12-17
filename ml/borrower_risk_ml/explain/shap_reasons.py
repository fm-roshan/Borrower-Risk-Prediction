"""SHAP: the top three reasons behind each prediction (plan day 11)."""

import numpy as np
import pandas as pd
import shap

from borrower_risk_ml.models.bundle import PDModel

RATINGS = ["AAA", "AA+", "AA", "AA-", "A+", "A", "A-", "BBB+", "BBB", "BBB-", "BB+", "BB", "BB-", "B+", "B", "B-", "C", "D"]


def contributions(model: PDModel, X: pd.DataFrame) -> pd.DataFrame:
    """Each feature's push on the model's log-odds for each row (positive = raises risk).

    Tree models (XGBoost, Random Forest, LightGBM, CatBoost): SHAP TreeExplainer. Logistic Regression: the exact linear SHAP value, coefficient x scaled input
    (the scaler centres every feature, so the baseline is the training mean).
    """
    M = model._matrix(X)
    if model.algorithm != "logistic":
        values = shap.TreeExplainer(model.estimator).shap_values(M)
        if isinstance(values, list):  # older SHAP: one array per class
            values = values[-1]
        values = np.asarray(values)
        if values.ndim == 3:  # newer SHAP: rows x features x classes
            values = values[:, :, -1]
    else:
        Z = model.estimator[:-1].transform(M)
        values = Z * model.estimator[-1].coef_[0]
    return pd.DataFrame(np.asarray(values), index=M.index, columns=model.feature_names)


def format_value(unit: str, value: float) -> str:
    if unit == "flag":
        return "yes" if value > 0 else "no"
    if unit == "notch":
        return RATINGS[int(np.clip(round(value), 1, len(RATINGS))) - 1]
    return {
        "x": f"{value:.1f}x", "pct": f"{value:.1f}%", "frac": f"{value * 100:.0f}%", "bps": f"{value:.0f} bps",
        "yrs": f"{value:.1f} years", "days": f"{value:.0f} days", "notches": f"{value:+.0f} notches",
        "score": f"{value:.2f}", "count": f"{value:.0f}",
    }.get(unit, f"{value:.2f}")


def reason_text(feature: str, value: float, labels: dict) -> str:
    label, unit = labels.get(feature, [feature.replace("_", " "), ""])
    return f"{label}: {format_value(unit, value)}" if pd.notna(value) else f"{label}: not available"


def top_reasons(model: PDModel, X: pd.DataFrame, labels: dict, k: int = 3) -> list[list[dict]]:
    """For each row of X, up to k features that raise the risk most. Fewer when fewer push risk up."""
    contrib = contributions(model, X)
    M = model._matrix(X)
    out = []
    for i in range(len(M)):
        row = contrib.iloc[i]
        picks = row[row > 0].sort_values(ascending=False).head(k)
        out.append([
            {"feature": f, "value": None if pd.isna(M.iloc[i][f]) else round(float(M.iloc[i][f]), 4),
             "shap": round(float(v), 4), "text": reason_text(f, M.iloc[i][f], labels)}
            for f, v in picks.items()
        ])
    return out
