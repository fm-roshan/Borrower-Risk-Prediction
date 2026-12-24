"""Features -> training -> scoring -> ranking, end to end over the API, on a tiny seeded database."""

import numpy as np
import pandas as pd
import pytest
from borrower_risk_ml.features.build import model_columns
from borrower_risk_ml.models.bundle import PDModel
from borrower_risk_ml.models.calibration import NoCalibration
from borrower_risk_ml.models.logistic import train_logistic
from sqlalchemy import func, select

from app.db.models import FactorDefinition, FeatureValue, ModelVersion, Prediction, ScorecardResult
from app.extensions import db
from tests.test_pipeline import _seed

pytestmark = pytest.mark.filterwarnings("ignore")


@pytest.fixture
def world(app, client):
    _seed()
    db.session.add_all([FactorDefinition(code=c, category="borrower", term=c, weight=w, direction="higher_is_riskier")
                        for c, w in [("debt_to_ebitda", 9), ("interest_coverage", 8)]])
    db.session.commit()
    assert client.post("/api/pipeline/snapshots").status_code == 201
    return client


def _register_champion(tmp_path):
    """A small logistic model on random data stands in for a trained champion (training needs more positives than 3 borrowers give)."""
    cols = model_columns()
    rng = np.random.default_rng(0)
    X = pd.DataFrame(rng.normal(size=(60, len(cols))), columns=cols)
    y = (X.iloc[:, 0] > 0).astype(int)
    model = PDModel("logistic", train_logistic(X, y), NoCalibration().fit(X.iloc[:, 0], y), cols, "v3", "pd3m-logistic", "1")
    path = tmp_path / "model.joblib"
    model.save(path)
    db.session.add(ModelVersion(name="pd3m-logistic", version="1", algorithm="logistic", feature_version="v3",
                                calibration_method="none", is_champion=True, artifact_path=str(path),
                                metrics={"valid": {"pr_auc": 0.5}, "test": {"pr_auc": 0.4}}))
    db.session.commit()


def test_feature_pipeline_stores_features_and_scorecard_for_every_snapshot(world):
    r = world.post("/api/pipeline/features")
    assert r.status_code == 201, r.get_json()
    stats = r.get_json()["stats"]
    snaps = world.get("/api/pipeline/snapshots/summary").get_json()["total"]
    assert db.session.scalar(select(func.count()).select_from(FeatureValue)) == snaps == stats["snapshots"]
    assert db.session.scalar(select(func.count()).select_from(ScorecardResult)) == snaps
    assert stats["leakage_check"]["mismatches"] == 0 and stats["leakage_check"]["sampled"] > 0
    row = db.session.execute(select(FeatureValue)).scalars().first()
    assert row.features["is_lender"] == 0.0


def test_features_pipeline_is_idempotent(world):
    for _ in range(2):
        assert world.post("/api/pipeline/features").status_code == 201
    assert db.session.scalar(select(func.count()).select_from(FeatureValue)) == world.get("/api/pipeline/snapshots/summary").get_json()["total"]


def test_training_fails_cleanly_when_there_are_too_few_defaults(world):
    world.post("/api/pipeline/features")
    r = world.post("/api/pipeline/train")
    assert r.status_code == 500
    assert "too thin" in r.get_json()["error"] and r.get_json()["status"] == "failed"


def test_scoring_needs_a_champion_first(world):
    world.post("/api/pipeline/features")
    assert world.post("/api/scoring/score-all").status_code == 409
    assert world.post("/api/scoring/score", json={"borrower": "B2"}).status_code == 409
    assert world.get("/api/models/champion").status_code == 404
    assert world.get("/api/risk/ranked").get_json() == {"scoring_run_id": None, "count": 0, "items": []}


def test_score_rank_and_borrower_endpoints(world, tmp_path):
    world.post("/api/pipeline/features")
    _register_champion(tmp_path)
    assert world.get("/api/models/champion").get_json()["label"] == "pd3m-logistic-v1"

    r = world.post("/api/scoring/score-all")
    assert r.status_code == 201, r.get_json()
    # B1 is already in default, so only B2 and B3 are scored
    assert r.get_json()["borrowers_scored"] == 2 and r.get_json()["model_version"] == "pd3m-logistic-v1"
    assert db.session.scalar(select(func.count()).select_from(Prediction)) == 2

    ranked = world.get("/api/risk/ranked").get_json()
    assert [i["rank"] for i in ranked["items"]] == [1, 2]
    assert {i["borrower_code"] for i in ranked["items"]} == {"B2", "B3"}
    pds = [i["pd_3m"] for i in ranked["items"]]
    assert pds == sorted(pds, reverse=True) and all(0 <= p <= 1 for p in pds)
    assert len(world.get("/api/risk/ranked?limit=1").get_json()["items"]) == 1
    assert {"risk_band", "scorecard_score", "top_reasons", "model_version", "sector", "is_new"} <= set(ranked["items"][0])
    assert all(i["is_new"] for i in ranked["items"])  # borrowers created just now carry the NEW tag

    one = world.post("/api/scoring/score", json={"borrower": "B2"})
    assert one.status_code == 200 and one.get_json()["borrower_code"] == "B2" and len(one.get_json()["top_reasons"]) <= 3
    assert world.post("/api/scoring/score", json={"borrower": "B1"}).status_code == 404  # already defaulted
    assert world.post("/api/scoring/score", json={"borrower": "NOPE"}).status_code == 404
    assert world.post("/api/scoring/score", json={}).status_code == 400
    assert world.post("/api/scoring/score", json={"borrower": "B2", "as_of_date": "not-a-date"}).status_code == 400

    detail = world.get("/api/borrowers/B2").get_json()
    assert detail["latest_prediction"]["model_version"] == "pd3m-logistic-v1" and len(detail["history"]) == 1
    assert len(world.get("/api/borrowers").get_json()) == 3
    assert world.get("/api/borrowers/NOPE").status_code == 404
    assert world.get("/api/models").get_json()[0]["is_champion"] is True


def test_run_all_stops_at_the_first_failed_step(world):
    r = world.post("/api/pipeline/run-all")
    assert r.status_code == 500
    steps = [(x["pipeline"], x["status"]) for x in r.get_json()["runs"]]
    assert steps == [("snapshots", "done"), ("features", "done"), ("train", "failed")]


def test_features_fail_with_a_clear_message_without_the_factor_catalog(app, client):
    _seed()
    client.post("/api/pipeline/snapshots")
    r = client.post("/api/pipeline/features")
    assert r.status_code == 500 and "factor_definitions is empty" in r.get_json()["error"]
