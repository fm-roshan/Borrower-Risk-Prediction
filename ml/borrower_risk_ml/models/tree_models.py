"""Random Forest, LightGBM and CatBoost, each with a small parameter grid (same shape as the XGBoost grid)."""

import pandas as pd
from catboost import CatBoostClassifier
from lightgbm import LGBMClassifier
from sklearn.ensemble import RandomForestClassifier

from borrower_risk_ml.evaluation.metrics import evaluate


def _imbalance(y) -> float:
    y = pd.Series(y).astype(int)
    return float((y == 0).sum() / max(1, (y == 1).sum()))


def _grid_fit(make, X_train, y_train, X_valid, y_valid, grid: list[dict], fixed: dict | None) -> list[dict]:
    y = pd.Series(y_train).astype(int)
    runs = []
    for params in grid:
        model = make({**(fixed or {}), **params}).fit(X_train, y)
        runs.append({"params": params, "model": model, "valid": evaluate(y_valid, model.predict_proba(X_valid)[:, 1])})
    return runs


def train_random_forest(X_train, y_train, X_valid, y_valid, grid, fixed=None) -> list[dict]:
    """Balanced class weights; scikit-learn forests accept missing values natively."""
    return _grid_fit(lambda p: RandomForestClassifier(**p, class_weight="balanced_subsample"),
                     X_train, y_train, X_valid, y_valid, grid, fixed)


def train_lightgbm(X_train, y_train, X_valid, y_valid, grid, fixed=None) -> list[dict]:
    w = _imbalance(y_train)
    return _grid_fit(lambda p: LGBMClassifier(**p, scale_pos_weight=w, verbose=-1),
                     X_train, y_train, X_valid, y_valid, grid, fixed)


def train_catboost(X_train, y_train, X_valid, y_valid, grid, fixed=None) -> list[dict]:
    w = _imbalance(y_train)
    return _grid_fit(lambda p: CatBoostClassifier(**p, scale_pos_weight=w, verbose=0, allow_writing_files=False),
                     X_train, y_train, X_valid, y_valid, grid, fixed)
