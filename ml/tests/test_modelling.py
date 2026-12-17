"""Scorecard, metrics, calibration, split, training, SHAP reasons and champion pick (plan days 7-12)."""

import numpy as np
import pandas as pd
import pytest

from borrower_risk_ml.evaluation.metrics import evaluate
from borrower_risk_ml.evaluation.validation import check_split, out_of_time_split
from borrower_risk_ml.explain.shap_reasons import format_value, reason_text, top_reasons
from borrower_risk_ml.models.bundle import PDModel
from borrower_risk_ml.models.calibration import PlattCalibrator, calibrate
from borrower_risk_ml.models.compare import pick_champion
from borrower_risk_ml.pipelines.score import latest_snapshots, pd_band
from borrower_risk_ml.pipelines.train import fit_candidates
from borrower_risk_ml.scorecard.expert_scorecard import risk_band, score, severity

pytestmark = pytest.mark.filterwarnings("ignore")


def test_severity_is_linear_between_good_and_bad_and_clipped():
    s = severity(pd.Series([2.0, 4.0, 6.0, 9.0, np.nan]), {"good": 2.0, "bad": 6.0})
    assert s.iloc[:4].tolist() == [0.0, 0.5, 1.0, 1.0]
    assert np.isnan(s.iloc[4])
    flag = severity(pd.Series([0.0, 1.0, np.nan]), {"flag": True})
    assert flag.iloc[:2].tolist() == [0.0, 1.0] and np.isnan(flag.iloc[2])


def test_scorecard_weighted_average_skips_unknown_and_assigns_band():
    cfg = {"bands": [{"name": "Low", "from": 0}, {"name": "High", "from": 50}],
           "factors": {"a": {"good": 0, "bad": 10}, "b": {"good": 0, "bad": 10}}}
    X = pd.DataFrame({"a": [10.0, 0.0, 10.0], "b": [10.0, 0.0, np.nan]}, index=[1, 2, 3])
    out = score(X, {"a": 3, "b": 1}, cfg)
    assert out["total_score"].tolist() == [100.0, 0.0, 100.0]  # row 3 only has factor a, weights renormalised
    assert out["risk_band"].tolist() == ["High", "Low", "High"]
    assert risk_band(pd.Series([49.9, 50.0]), cfg["bands"]).tolist() == ["Low", "High"]


def test_metrics_on_perfect_and_reversed_ranking():
    y = [0, 0, 0, 1, 1]
    perfect = evaluate(y, [0.1, 0.2, 0.3, 0.8, 0.9])
    assert perfect["roc_auc"] == 1.0 and perfect["pr_auc"] == 1.0 and perfect["ks"] == 1.0
    assert evaluate(y, [0.9, 0.8, 0.7, 0.2, 0.1])["roc_auc"] == 0.0


def test_platt_calibration_is_monotone_and_a_probability():
    rng = np.random.default_rng(0)
    raw = rng.uniform(0, 1, 300)
    y = (rng.uniform(0, 1, 300) < raw).astype(int)
    cal = PlattCalibrator().fit(raw, y)
    p = cal.predict(np.linspace(0, 1, 20))
    assert (np.diff(p) >= 0).all() and p.min() >= 0 and p.max() <= 1
    assert calibrate(raw, y, "none").method == "none"


def test_out_of_time_split_boundaries_and_thin_split_error():
    df = pd.DataFrame({"as_of_date": pd.to_datetime(["2024-01-31", "2024-06-30", "2024-07-31", "2025-01-31"]), "y": [1, 0, 1, 1]})
    tr, va, te = out_of_time_split(df, "as_of_date", "2024-06-30", "2024-12-31")
    assert (len(tr), len(va), len(te)) == (2, 1, 1)  # a split date belongs to the earlier part
    assert check_split({"train": tr, "valid": va, "test": te}, "y", {"train": 1})["train"] == {"rows": 2, "positives": 1}
    with pytest.raises(ValueError, match="too thin"):
        check_split({"train": tr, "valid": va, "test": te}, "y", {"valid": 2})


def test_pd_band_uses_highest_reached_threshold():
    bands = [{"name": "Low", "from": 0.0}, {"name": "High", "from": 0.1}, {"name": "Critical", "from": 0.3}]
    assert [pd_band(p, bands) for p in (0.0, 0.099, 0.1, 0.5)] == ["Low", "Low", "High", "Critical"]


def test_latest_snapshots_drops_borrowers_already_in_default():
    frame = pd.DataFrame({
        "borrower_id": [1, 1, 2, 2], "as_of_date": pd.to_datetime(["2025-01-31", "2025-02-28"] * 2),
        "is_active": [True, True, True, False]})
    kept = latest_snapshots(frame)
    assert kept["borrower_id"].tolist() == [1] and kept["as_of_date"].iloc[0] == pd.Timestamp("2025-02-28")
    early = latest_snapshots(frame, "2025-01-31")  # as of January borrower 2 was still healthy
    assert sorted(early["borrower_id"]) == [1, 2]


def _synthetic(n_months=36, n_borrowers=40, seed=1):
    """Default risk is driven by 'leverage'; 'noise' is irrelevant."""
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2023-01-31", periods=n_months, freq="ME")
    rows = []
    for b in range(n_borrowers):
        for d in dates:
            lev = rng.normal(3, 1.5)
            rows.append({"borrower_id": b, "as_of_date": d, "leverage": lev, "noise": rng.normal(),
                         "default_3m": int(rng.uniform() < 1 / (1 + np.exp(-(lev - 6) * 2.5)))})
    return pd.DataFrame(rows)


CFG = {
    "target": "default_3m", "split": {"train_end": "2024-12-31", "valid_end": "2025-06-30", "min_positives": {"train": 3, "valid": 1, "test": 1}},
    "logistic_regression": {"C": 1.0}, "xgboost_fixed": {"n_estimators": 30, "learning_rate": 0.2},
    "xgboost_grid": [{"max_depth": 2}, {"max_depth": 3}], "calibration": "sigmoid",
    "random_forest_fixed": {"n_estimators": 40, "random_state": 1}, "random_forest_grid": [{"max_depth": 3}, {"max_depth": 4}],
    "lightgbm_fixed": {"n_estimators": 40, "min_child_samples": 5, "random_state": 1}, "lightgbm_grid": [{"num_leaves": 4}],
    "catboost_fixed": {"iterations": 40, "random_seed": 1}, "catboost_grid": [{"depth": 3}],
}


@pytest.fixture(scope="module")
def fitted():
    df = _synthetic()
    return df, fit_candidates(df, CFG, ["leverage", "noise"])


def test_training_learns_the_real_driver_and_calibrates(fitted):
    _, fit = fitted
    assert set(fit["candidates"]) == {"logistic", "xgboost", "random_forest", "lightgbm", "catboost"}
    assert len(fit["xgboost_runs"]) == 2 and len(fit["grid_runs"]["random_forest"]) == 2
    for c in fit["candidates"].values():
        assert c["valid"]["roc_auc"] > 0.8 and c["test"]["roc_auc"] > 0.8
        assert c["calibrator"].method == "sigmoid"
    assert pick_champion(fit["candidates"], "pr_auc") in fit["candidates"]


def test_top_reasons_point_at_the_driver_and_only_list_risk_raisers(fitted):
    df, fit = fitted
    labels = {"leverage": ["Leverage", "x"]}
    for name, c in fit["candidates"].items():
        model = PDModel(c["algorithm"], c["estimator"], c["calibrator"], ["leverage", "noise"], "v1", f"t-{name}", "1")
        X = pd.DataFrame({"leverage": [9.0, 0.5], "noise": [0.0, 0.0]})
        risky, safe = top_reasons(model, X, labels)
        assert risky[0]["feature"] == "leverage" and risky[0]["text"] == "Leverage: 9.0x" and risky[0]["shap"] > 0
        assert len(risky) <= 3 and all(r["shap"] > 0 for r in risky + safe)
        assert model.predict_pd(X)[0] > model.predict_pd(X)[1]


def test_model_bundle_round_trips_through_disk(fitted, tmp_path):
    _, fit = fitted
    c = fit["candidates"]["xgboost"]
    model = PDModel(c["algorithm"], c["estimator"], c["calibrator"], ["leverage", "noise"], "v1", "t", "7")
    model.save(tmp_path / "m" / "model.joblib")
    loaded = PDModel.load(tmp_path / "m" / "model.joblib")
    X = pd.DataFrame({"leverage": [1.0, 8.0], "noise": [0.1, -0.2]})
    assert loaded.label == "t-v7" and np.allclose(loaded.predict_pd(X), model.predict_pd(X))
    with pytest.raises(KeyError):
        loaded.predict_pd(X[["leverage"]])


def test_reason_text_formats_units():
    assert format_value("notch", 9.0) == "BBB" and format_value("flag", 1) == "yes" and format_value("frac", -0.25) == "-25%"
    assert reason_text("gross_npa", 7.5, {"gross_npa": ["Gross NPA", "pct"]}) == "Gross NPA: 7.5%"
    assert reason_text("gross_npa", float("nan"), {"gross_npa": ["Gross NPA", "pct"]}) == "Gross NPA: not available"
