"""XGBoost with a small parameter grid (plan day 9)."""

import pandas as pd
from xgboost import XGBClassifier

from borrower_risk_ml.evaluation.metrics import evaluate


def train_xgboost(X_train: pd.DataFrame, y_train, X_valid: pd.DataFrame, y_valid, grid: list[dict],
                  fixed: dict | None = None) -> list[dict]:
    """One fit per grid entry. Returns [{params, model, valid}] in grid order, `valid` = validation metrics."""
    y = pd.Series(y_train).astype(int)
    weight = float((y == 0).sum() / max(1, (y == 1).sum()))
    runs = []
    for params in grid:
        model = XGBClassifier(**{**(fixed or {}), **params}, scale_pos_weight=weight, eval_metric="aucpr",
                              tree_method="hist", verbosity=0).fit(X_train, y)
        runs.append({"params": params, "model": model, "valid": evaluate(y_valid, model.predict_proba(X_valid)[:, 1])})
    return runs
