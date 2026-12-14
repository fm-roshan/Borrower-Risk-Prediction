"""Metrics: ROC-AUC, PR-AUC, Brier, KS, top-decile capture (plan day 8)."""

import numpy as np
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score, roc_curve


def ks_statistic(y_true, y_prob) -> float:
    fpr, tpr, _ = roc_curve(y_true, y_prob)
    return float(np.max(tpr - fpr))


def top_decile_capture(y_true, y_prob) -> float:
    """Share of all positives found in the highest-scored 10% of rows."""
    y_true, y_prob = np.asarray(y_true), np.asarray(y_prob)
    n_top = max(1, int(np.ceil(0.1 * len(y_true))))
    top = np.argsort(-y_prob, kind="stable")[:n_top]
    return float(y_true[top].sum() / y_true.sum())


def evaluate(y_true, y_prob) -> dict:
    """All metrics for one set of scores. Rank metrics are NaN-free only when both classes are present."""
    y_true, y_prob = np.asarray(y_true).astype(int), np.asarray(y_prob, dtype=float)
    out = {"rows": int(len(y_true)), "positives": int(y_true.sum())}
    if out["positives"] == 0 or out["positives"] == len(y_true):
        return {**out, "roc_auc": None, "pr_auc": None, "ks": None, "top_decile_capture": None, "brier": None}
    out.update(
        roc_auc=float(roc_auc_score(y_true, y_prob)),
        pr_auc=float(average_precision_score(y_true, y_prob)),
        ks=ks_statistic(y_true, y_prob),
        top_decile_capture=top_decile_capture(y_true, y_prob),
        brier=float(brier_score_loss(y_true, np.clip(y_prob, 0, 1))),
    )
    return {k: (round(v, 4) if isinstance(v, float) else v) for k, v in out.items()}
