"""Compare candidates and pick the champion (plan day 10)."""

import pandas as pd


def compare_models(results: dict[str, dict]) -> pd.DataFrame:
    """results: name -> {"valid": metrics, "test": metrics}. One row per model with both splits side by side."""
    rows = []
    for name, r in results.items():
        row = {"model": name}
        for split in ("valid", "test"):
            for k in ("roc_auc", "pr_auc", "ks", "top_decile_capture", "brier"):
                row[f"{split}_{k}"] = (r.get(split) or {}).get(k)
        rows.append(row)
    return pd.DataFrame(rows)


def pick_champion(candidates: dict[str, dict], metric: str = "pr_auc") -> str:
    """Best validation `metric`, ties broken by validation ROC-AUC."""
    return max(candidates, key=lambda n: (candidates[n]["valid"].get(metric) or 0, candidates[n]["valid"].get("roc_auc") or 0))
