from datetime import date

from app.db import (
    Borrower,
    BorrowerFinancials,
    BorrowerSnapshot,
    FeatureValue,
    ModelVersion,
    Prediction,
    ScoringRun,
    Sector,
)
from app.extensions import db


def test_all_tables_created(app):
    assert len(db.metadata.tables) == 25


def test_borrower_to_prediction_chain(app):
    sector = Sector(name="NBFC")
    borrower = Borrower(borrower_code="B001", name="Acme Finance", is_lender=True)
    db.session.add_all([sector, borrower])
    db.session.flush()
    borrower.sector_id = sector.id

    db.session.add(
        BorrowerFinancials(
            borrower_id=borrower.id,
            period_end_date=date(2026, 3, 31),
            available_date=date(2026, 5, 15),
            debt_to_ebitda=4.5,
            interest_coverage=2.1,
            gross_npa_pct=4.2,
        )
    )
    snap = BorrowerSnapshot(borrower_id=borrower.id, as_of_date=date(2026, 6, 1), default_3m=False)
    model = ModelVersion(name="borrower-risk-pd3m", version="1", algorithm="xgboost", is_champion=True)
    db.session.add_all([snap, model])
    db.session.flush()

    db.session.add(FeatureValue(snapshot_id=snap.id, feature_version="v1", features={"debt_to_ebitda": 4.5}))
    run = ScoringRun(model_version_id=model.id, as_of_date=date(2026, 6, 1), status="done")
    db.session.add(run)
    db.session.flush()

    db.session.add(
        Prediction(
            scoring_run_id=run.id,
            snapshot_id=snap.id,
            borrower_id=borrower.id,
            as_of_date=date(2026, 6, 1),
            pd_3m=0.12,
            risk_rank=1,
            top_reasons=[{"feature": "debt_to_ebitda", "shap": 0.4, "text": "High leverage"}],
            model_version="1",
            feature_version="v1",
        )
    )
    db.session.commit()

    pred = db.session.execute(db.select(Prediction)).scalar_one()
    assert pred.pd_3m == 0.12
    assert pred.top_reasons[0]["feature"] == "debt_to_ebitda"
