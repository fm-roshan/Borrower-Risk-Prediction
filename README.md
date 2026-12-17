# Borrower Risk AI

Predicts each borrower's **3-month Probability of Default (PD)**, ranks active borrowers by risk,
and gives the **top three reasons** (SHAP) behind each prediction, for review by fund managers
and credit teams.

## Repository layout

```
.
├── ml/                     # Person 1: data and ML (installable package: borrower_risk_ml)
│   ├── borrower_risk_ml/
│   │   ├── data/           # PostgreSQL extraction
│   │   ├── labels/         # default-event logic, reconciliation, default_3m label
│   │   ├── snapshots/      # point-in-time borrower snapshots
│   │   ├── features/       # financial, rating, spread, trend, event features
│   │   ├── scorecard/      # expert/rule-based risk score
│   │   ├── models/         # Logistic Regression, XGBoost, calibration, comparison
│   │   ├── explain/        # SHAP top-3 reasons
│   │   ├── evaluation/     # metrics and validation
│   │   ├── pipelines/      # build dataset → train → score entrypoints
│   │   └── tracking.py     # MLflow helpers
│   ├── configs/            # YAML: default definition, features, scorecard, training
│   ├── notebooks/          # exploration only; production code lives in the package
│   └── tests/
├── backend/                # Person 2: Flask REST API, DB schema, Alembic, batch scoring
│   ├── app/
│   │   ├── api/            # blueprints: health, borrowers, scoring, risk ranking
│   │   ├── db/models/      # SQLAlchemy models: reference, source factor data, ML tables
│   │   └── services/       # champion model loading, scoring, batch score-all
│   ├── migrations/         # Alembic
│   └── tests/
├── frontend/               # React (Vite) ranked risk table
└── docs/                   # default definition, data dictionary, model card
```

## Pipeline

1. Data collection: borrower, rating, financial and default-event data from PostgreSQL
2. Default definition: business-approved event and `default_3m` label
3. Point-in-time snapshots: only information available on the observation date
4. Feature engineering: financial, rating, spread, trend, event and sector features (23, each readable as a trend or red flag)
5. Risk scoring and modelling: expert scorecard, Logistic Regression, XGBoost
6. Evaluation and calibration
7. Explanations: SHAP top three reasons per borrower
8. Storage and presentation: versioned predictions and a ranked borrower risk table

## Getting started

Requires Python 3.12, Node 18+ and PostgreSQL 18.

```bash
cp .env.example .env                 # set DATABASE_* values

python3.12 -m venv .venv && source .venv/bin/activate
pip install -e "ml[dev]" -r backend/requirements.txt
```

### Database

Restore the shared backup (`borrower-risk-mgmt-dump-borrower_risk_management-*.sql`). Despite the `.sql`
extension it is a PostgreSQL custom-format archive, so use `pg_restore`, not `psql -f`:

```bash
createdb borrower_risk_management
pg_restore --no-owner --no-privileges -d borrower_risk_management <path-to-backup-file>
```

This restores the schema, the sample data (50 borrowers x 12 quarters) and the Alembic version.
After pulling new migrations, run `cd backend && alembic upgrade head`.

### Run

```bash
cd backend && flask --app wsgi run --port 8000      # API on :8000
cd frontend && npm install && npm run dev           # UI on :5173
pytest ml/tests backend/tests                       # tests
```

On macOS XGBoost needs OpenMP once: `brew install libomp`. Experiment tracking uses a local MLflow database (`mlflow.db`, git-ignored); `mlflow ui --backend-store-uri sqlite:///mlflow.db` opens it.

## Dashboard

`cd frontend && npm install && npm run dev` opens http://localhost:5173 (the API must be running on :8000).
Tabs: **Risk table** (ranked PD, filters, top reasons), **Borrowers** (detail, history, "score now"), **Models** (champion and comparison with the scorecard), **Pipeline** (run each step, data counts, run history). If the table is empty, open Pipeline and press "Run everything".

## Using the API (Postman)

Import [docs/postman_collection.json](docs/postman_collection.json) (base URL `http://localhost:8000`).
With the database loaded, `POST /api/pipeline/run-all` runs everything in about 3 seconds and the GET endpoints then return data.

| Method and path | What it does |
|---|---|
| `POST /api/pipeline/run-all` | snapshots, features, training, scoring, in order; stops at the first failure |
| `POST /api/pipeline/snapshots` · `/features` · `/train` · `/score` | one step at a time; each is recorded in `pipeline_runs` |
| `GET /api/pipeline/runs` · `/runs/<id>` · `/snapshots/summary` | run history, snapshot counts |
| `GET /api/models` · `/api/models/champion` | trained models, validation/test metrics next to the scorecard baseline |
| `POST /api/scoring/score` `{"borrower": "B017"}` | score one borrower now (not stored); optional `as_of_date` |
| `POST /api/scoring/score-all` | score every active borrower, store a versioned scoring run |
| `GET /api/risk/ranked?limit=20&band=High` | the ranked table: PD, band, scorecard score, top 3 reasons, model version |
| `GET /api/ingest/template` | download the Excel template (Instructions, Borrowers, Financials sheets) |
| `POST /api/ingest/borrowers` (form field `file`, optional `?assess=false`) | upload the filled template (reported figures such as revenue, EBITDA, debt; ratios are calculated by the pipeline): validates everything, saves borrowers and quarterly financials, then scores them with the current model (no retraining). 422 and nothing saved if any row is bad |
| `GET /api/borrowers` · `/api/borrowers/<code>` | borrower list; detail with latest prediction and history |

Borrowers already in default are not scored (their risk is realised); the ranking covers the rest.

## Snapshot pipeline

Builds the month-end point-in-time snapshots with their `default_3m` labels (see [docs/default_definition.md](docs/default_definition.md)).
Each run is recorded in `pipeline_runs`; bad data (duplicate snapshots, snapshots before a borrower's data was available, no snapshots) aborts the run before anything is written.

```bash
curl -X POST localhost:8000/api/pipeline/snapshots     # run it (inline, takes a few seconds)
curl localhost:8000/api/pipeline/snapshots/summary     # counts from borrower_snapshots
curl localhost:8000/api/pipeline/runs                  # run history (also /runs/<id>)
python -m borrower_risk_ml.pipelines.build_dataset     # the same build from the command line
```

## Working together

- Branch from `main`, open a pull request, and merge after review. Don't push directly to `main`.
- Person 1 (Data & ML) works mainly in `ml/`; Person 2 (Backend & App) in `backend/` and `frontend/`.
- Schema changes go through Alembic only (`alembic revision --autogenerate`). Pull and run
  `alembic upgrade head` before creating a migration, and avoid two people adding migrations at the same time.
- Never commit `.env`.

## Tech stack

PostgreSQL · Python · Pandas · scikit-learn · XGBoost · SHAP · MLflow · Flask · React · Alembic · pytest
