"""Train, calibrate and compare the models, then register the champion (plan days 8-12).

Run:  python -m borrower_risk_ml.pipelines.train
Each run adds model_versions rows (Logistic Regression and the best run of each tree model) and flags one champion.
"""

import json
import sys

import numpy as np
import pandas as pd
import sqlalchemy as sa

from borrower_risk_ml.config import PROJECT_ROOT, load_config
from borrower_risk_ml.data.db import get_engine
from borrower_risk_ml.data.tables import model_versions, utcnow
from borrower_risk_ml.evaluation.metrics import evaluate
from borrower_risk_ml.evaluation.validation import check_split, out_of_time_split
from borrower_risk_ml.features.build import model_columns
from borrower_risk_ml.models.bundle import PDModel
from borrower_risk_ml.models.calibration import calibrate
from borrower_risk_ml.models.compare import compare_models, pick_champion
from borrower_risk_ml.models.dataset import load_training_frame
from borrower_risk_ml.models.logistic import train_logistic
from borrower_risk_ml.models.tree_models import train_catboost, train_lightgbm, train_random_forest
from borrower_risk_ml.models.xgboost_model import train_xgboost
from borrower_risk_ml.tracking import tracked_run


def fit_candidates(df: pd.DataFrame, cfg: dict, feature_names: list[str]) -> dict:
    """Train Logistic Regression and each tree-model grid (XGBoost, Random Forest, LightGBM, CatBoost) on the train split; calibrate on validation; score test.

    df needs the target column, as_of_date and the feature columns. Returns candidates and the split info.
    """
    target = cfg["target"]
    train, valid, test = out_of_time_split(df, "as_of_date", cfg["split"]["train_end"], cfg["split"]["valid_end"])
    split_info = check_split({"train": train, "valid": valid, "test": test}, target, cfg["split"]["min_positives"])
    Xtr, Xva, Xte = (p[feature_names] for p in (train, valid, test))
    ytr, yva, yte = (p[target].astype(int) for p in (train, valid, test))

    raw = {}
    lr = train_logistic(Xtr, ytr, cfg["logistic_regression"])
    raw["logistic"] = {"algorithm": "logistic", "estimator": lr, "params": cfg["logistic_regression"]}
    families = {  # algorithm -> (trainer, config key prefix)
        "xgboost": train_xgboost, "random_forest": train_random_forest,
        "lightgbm": train_lightgbm, "catboost": train_catboost,
    }
    all_runs = {}
    for algo, trainer in families.items():
        if not cfg.get(f"{algo}_grid"):
            continue
        runs = trainer(Xtr, ytr, Xva, yva, cfg[f"{algo}_grid"], cfg.get(f"{algo}_fixed"))
        best = max(runs, key=lambda r: (r["valid"]["pr_auc"] or 0, r["valid"]["roc_auc"] or 0))
        raw[algo] = {"algorithm": algo, "estimator": best["model"], "params": best["params"]}
        all_runs[algo] = runs
    runs = all_runs.get("xgboost", [])

    candidates = {}
    for name, c in raw.items():
        est = c["estimator"]
        s_va, s_te = est.predict_proba(Xva)[:, 1], est.predict_proba(Xte)[:, 1]
        cal = calibrate(s_va, yva, cfg["calibration"])
        candidates[name] = {**c, "calibrator": cal, "valid": evaluate(yva, s_va),
                            "test": evaluate(yte, s_te), "test_calibrated": evaluate(yte, cal.predict(s_te))}
    scorecard = {}
    if "scorecard_score" in df.columns:
        scorecard = {"valid": evaluate(yva, valid["scorecard_score"].fillna(0)), "test": evaluate(yte, test["scorecard_score"].fillna(0))}
    return {"candidates": candidates, "xgboost_runs": runs, "grid_runs": all_runs, "scorecard": scorecard, "split": split_info}


def next_version(engine, name: str) -> str:
    with engine.connect() as conn:
        n = conn.execute(sa.text("SELECT COUNT(*) FROM model_versions WHERE name = :n"), {"n": name}).scalar()
    return str(int(n) + 1)


def run(engine=None, config: dict | None = None, log_mlflow: bool = True, artifact_root=None) -> dict:
    engine = engine or get_engine()
    cfg = config or load_config("training")
    fcfg = load_config("features")
    scard = load_config("scorecard")
    feature_names = model_columns()

    frame = load_training_frame(engine, cfg["feature_version"], scard["version"])
    df = frame[frame["is_active"] & frame[cfg["target"]].notna()].copy()
    df[cfg["target"]] = df[cfg["target"]].astype(int)
    fit = fit_candidates(df, cfg, feature_names)
    cands = fit["candidates"]
    champion = pick_champion(cands, cfg["selection_metric"])

    comparison = compare_models({
        "scorecard": fit["scorecard"], **{n: {"valid": c["valid"], "test": c["test_calibrated"]} for n, c in cands.items()}
    })

    root = artifact_root or PROJECT_ROOT
    stamp = utcnow()
    registered = []
    with engine.begin() as conn:
        conn.execute(model_versions.update().values(is_champion=False))
        for name, c in cands.items():
            full_name = f"{cfg['model_name']}-{name}"
            version = next_version(engine, full_name)
            bundle = PDModel(c["algorithm"], c["estimator"], c["calibrator"], feature_names, cfg["feature_version"],
                             full_name, version, c["params"])
            rel = f"{cfg['artifact_dir']}/{full_name}-v{version}/model.joblib"
            bundle.save(root / rel)
            with tracked_run(f"{full_name}-v{version}", log_mlflow) as log:
                log.params({"algorithm": name, "feature_version": cfg["feature_version"], "calibration": cfg["calibration"],
                            "n_features": len(feature_names), **{f"param_{k}": v for k, v in c["params"].items()}})
                log.metrics(c["valid"], "valid_")
                log.metrics(c["test_calibrated"], "test_")
                log.artifact(root / rel)
            metrics = {"valid": c["valid"], "test_raw": c["test"], "test": c["test_calibrated"], "params": c["params"],
                       "split": fit["split"], "scorecard_baseline": fit["scorecard"], "mlflow_error": log.error}
            conn.execute(model_versions.insert().values(
                name=full_name, version=version, algorithm=c["algorithm"], mlflow_run_id=log.run_id,
                feature_version=cfg["feature_version"], calibration_method=c["calibrator"].method, threshold=None,
                is_champion=(name == champion), metrics=json.loads(json.dumps(metrics)), artifact_path=rel, created_at=stamp))
            registered.append({"model": full_name, "version": version, "champion": name == champion, "mlflow_run_id": log.run_id})
    return {
        "champion": next(r["model"] + "-v" + r["version"] for r in registered if r["champion"]),
        "split": fit["split"],
        "comparison": json.loads(comparison.round(4).to_json(orient="records")),
        "grid_runs": {a: [{"params": r["params"], "valid": r["valid"]} for r in rs] for a, rs in fit["grid_runs"].items()},
        "registered": registered,
    }


def main() -> None:
    result = run()
    print("split:", result["split"])
    print(pd.DataFrame(result["comparison"]).to_string(index=False))
    print("champion:", result["champion"])


if __name__ == "__main__":
    sys.exit(main())
