"""Logistic Regression baseline (plan day 8)."""

import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


def train_logistic(X_train: pd.DataFrame, y_train, params: dict | None = None) -> Pipeline:
    p = {"C": 1.0, "class_weight": "balanced", "max_iter": 2000, **(params or {})}
    model = Pipeline([
        ("impute", SimpleImputer(strategy="median", keep_empty_features=True)),
        ("scale", StandardScaler()),
        ("lr", LogisticRegression(**p)),
    ])
    return model.fit(X_train, y_train)
