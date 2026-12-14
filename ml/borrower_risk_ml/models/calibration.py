"""Probability calibration fitted on the validation split (plan day 10)."""

import numpy as np
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression


def _logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p)).reshape(-1, 1)


class PlattCalibrator:
    """Sigmoid calibration: logistic regression on the logit of the raw score."""

    method = "sigmoid"

    def fit(self, raw, y):
        self.lr_ = LogisticRegression(C=1e6, max_iter=1000).fit(_logit(raw), y)
        return self

    def predict(self, raw):
        return self.lr_.predict_proba(_logit(raw))[:, 1]


class IsotonicCalibrator:
    method = "isotonic"

    def fit(self, raw, y):
        self.iso_ = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0).fit(raw, y)
        return self

    def predict(self, raw):
        return self.iso_.predict(raw)


class NoCalibration:
    method = "none"

    def fit(self, raw, y):
        return self

    def predict(self, raw):
        return np.asarray(raw, dtype=float)


def calibrate(raw_valid, y_valid, method: str = "sigmoid"):
    cls = {"sigmoid": PlattCalibrator, "isotonic": IsotonicCalibrator, "none": NoCalibration}[method]
    return cls().fit(raw_valid, y_valid)
