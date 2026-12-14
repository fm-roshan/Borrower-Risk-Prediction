"""Out-of-time split and split checks (plan day 12)."""

import pandas as pd


def out_of_time_split(df: pd.DataFrame, date_col: str, train_end: str, valid_end: str):
    """train: date <= train_end; valid: train_end < date <= valid_end; test: date > valid_end."""
    d = df[date_col]
    return df[d <= pd.Timestamp(train_end)], df[(d > pd.Timestamp(train_end)) & (d <= pd.Timestamp(valid_end))], df[d > pd.Timestamp(valid_end)]


def check_split(parts: dict[str, pd.DataFrame], target: str, minimum: dict[str, int]) -> dict[str, dict]:
    """Row and positive counts per split. Raises if a split has too few positives to train or judge on."""
    info = {name: {"rows": int(len(p)), "positives": int(p[target].sum())} for name, p in parts.items()}
    short = [f"{n}: {info[n]['positives']} positives (need {m})" for n, m in minimum.items() if info[n]["positives"] < m]
    if short:
        raise ValueError("split too thin: " + "; ".join(short) + ". Move the split dates in configs/training.yaml.")
    return info
