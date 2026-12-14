"""Leakage check (plan day 6): features must not change when everything dated after the snapshot is removed."""

import numpy as np
import pandas as pd

from borrower_risk_ml.features.build import build_features
from borrower_risk_ml.features.sources import available_as_of


def verify_no_lookahead(
    features: pd.DataFrame,
    snapshots: pd.DataFrame,
    sources: dict[str, pd.DataFrame],
    sample: int = 40,
    seed: int = 0,
    windows: dict | None = None,
    tolerance: float = 1e-9,
) -> list[dict]:
    """Rebuild features for a sample of snapshots from data known on their own date only.

    Returns the mismatches against the full build: empty means no snapshot used information from its future.
    """
    rng = np.random.default_rng(seed)
    pick = snapshots.iloc[rng.choice(len(snapshots), size=min(sample, len(snapshots)), replace=False)]
    mismatches = []
    for row in pick.itertuples():
        known = available_as_of(sources, row.as_of_date)
        redo = build_features(pd.DataFrame([row._asdict()]).drop(columns="Index", errors="ignore"), known, windows).iloc[0]
        full = features.loc[row.snapshot_id]
        for col in features.columns:
            a, b = full[col], redo[col]
            same = (pd.isna(a) and pd.isna(b)) or (not pd.isna(a) and not pd.isna(b) and abs(a - b) <= tolerance)
            if not same:
                mismatches.append({"snapshot_id": int(row.snapshot_id), "feature": col, "full": None if pd.isna(a) else float(a),
                                   "known_only": None if pd.isna(b) else float(b)})
    return mismatches


def assert_no_lookahead(*args, **kwargs) -> None:
    bad = verify_no_lookahead(*args, **kwargs)
    if bad:
        raise AssertionError(f"{len(bad)} feature values depend on data from after the snapshot date, e.g. {bad[:3]}")
