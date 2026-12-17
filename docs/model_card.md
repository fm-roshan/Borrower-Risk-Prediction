# Model Card: 3-Month PD

- **Intended use:** rank borrowers by 3-month default risk for fund-manager review. A decision aid, not an automatic decision.
- **Target:** `default_3m` (see [default_definition.md](default_definition.md)). Month-end snapshots; already-defaulted snapshots are kept but not trained on.
- **Features:** 23 point-in-time features (`feature_version` v3), each readable as a trend or a red flag: financial ratios and their trends, rating level, change and outlook, bond spread and its change, four event flags, sector default rate. Dropped to keep every reason explainable: news sentiment, macro (GDP, FX, rates and so on), rating-text tone, bond-structure terms and the 'value not reported' flags (v2 had 59). A leakage check rebuilds a sample of snapshots from data known on each date and requires identical values; it runs on every feature build.
- **Models compared:** expert scorecard (baseline), Logistic Regression, XGBoost (4-run grid). The champion is the model with the best validation PR-AUC.
- **Split (out of time):** train to 2025-09-30 (976 rows, 15 defaults); validation to 2026-02-28 (221, 8); test after (168, 7).
- **Calibration:** Platt (sigmoid), fitted on the validation split. Reported test metrics are after calibration.
- **Explanations:** SHAP. TreeExplainer for XGBoost; exact linear contributions for Logistic Regression. The three features pushing risk up the most are shown as text.
- **Risk bands (PD):** Low <2%, Medium 2-10%, High 10-30%, Critical 30%+ (`configs/training.yaml`). The scorecard band is returned separately.

## Results on the sample data (latest run)

Financial ratios are derived from reported figures (`financial_statements`) by `features/ratios.py` (see the data dictionary).

| Model | Valid ROC-AUC | Valid PR-AUC | Test ROC-AUC | Test PR-AUC | Test KS |
|---|---|---|---|---|---|
| Expert scorecard | 0.950 | 0.307 | 0.990 | 0.829 | 0.963 |
| Logistic Regression | 0.983 | 0.575 | 0.998 | 0.962 | 0.994 |
| XGBoost (champion) | 0.991 | 0.801 | 0.991 | 0.792 | 0.981 |

## Limitations

- **The sample data is synthetic and easy to separate**, so every model looks near-perfect. These numbers say the pipeline works, not how well it would do on real borrowers.
- **Very few defaults:** 30 in total, 8 in validation and 7 in test. One borrower moves PR-AUC by several points; the champion (best on validation) is below Logistic Regression and the scorecard on test. Treat the ranking between models as noise until there is more data.
- The calibrator is fitted on 8 defaults, so predicted PDs are rough. The scorecard score is 0-100 and not a probability (its Brier score in the metrics is not meaningful).
- 8 of the 10 sample defaults come from an insolvency filing 11-26 days before the recorded payment default. Which date counts is an open business decision.
- Borrowers already in default are not scored; with the sample data the 40 scored borrowers are all healthy, so most PDs are low.
