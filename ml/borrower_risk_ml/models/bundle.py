"""A trained, calibrated model plus everything needed to score and explain with it."""

from pathlib import Path

import joblib
import numpy as np
import pandas as pd


class PDModel:
    def __init__(self, algorithm: str, estimator, calibrator, feature_names: list[str], feature_version: str,
                 name: str, version: str, params: dict | None = None):
        self.algorithm, self.estimator, self.calibrator = algorithm, estimator, calibrator
        self.feature_names, self.feature_version = feature_names, feature_version
        self.name, self.version, self.params = name, version, params or {}

    @property
    def label(self) -> str:
        return f"{self.name}-v{self.version}"

    def _matrix(self, X: pd.DataFrame) -> pd.DataFrame:
        missing = [c for c in self.feature_names if c not in X.columns]
        if missing:
            raise KeyError(f"features missing for model {self.label}: {missing[:5]}")
        return X[self.feature_names].astype(float)

    def raw_scores(self, X: pd.DataFrame) -> np.ndarray:
        return self.estimator.predict_proba(self._matrix(X))[:, 1]

    def predict_pd(self, X: pd.DataFrame) -> np.ndarray:
        return self.calibrator.predict(self.raw_scores(X))

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self, path)

    @staticmethod
    def load(path: Path) -> "PDModel":
        return joblib.load(path)
