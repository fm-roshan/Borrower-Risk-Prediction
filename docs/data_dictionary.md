# Data Dictionary

Database: PostgreSQL `borrower_risk_management`, schema `public`. It is managed by Alembic (`backend/migrations`), and the models live in `backend/app/db/models/`.

## Point-in-time rule

Every source table has an effective date (`period_end_date`, `as_of_date`, `action_date`, `event_date` or `default_date`) and an `available_date`, which is when the fact became known. Snapshot and feature joins must use **`available_date <= snapshot.as_of_date`** so that no future data leaks into a snapshot.

## Tables

| Group | Table | Grain | Purpose |
|---|---|---|---|
| Reference | `sectors` | sector | Sector master |
| Reference | `issuer_groups` | group | Business groups, used for single-group exposure |
| Reference | `borrowers` | borrower | Borrower master; `is_lender` enables lender-only factors; `status` |
| Reference | `instruments` | instrument (ISIN) | Seniority, security, coupon, maturity, call/put dates |
| Reference | `funds` | fund | Fund master |
| Reference | `factor_definitions` | factor | Expert factor catalog (55 factors): weight, direction, threshold, source. Drives the scorecard |
| Source | `financial_statements` | borrower × period_end_date | Reported figures (revenue, EBITDA, EBIT, interest, debt, cash, cash flow; lender: advances, NPA, capital, ALM gap, borrowings). Ratios are derived from these by `features/ratios.py` |
| Source (deprecated) | `borrower_financials` | borrower × period_end_date | Old pre-computed ratios; no longer read by the pipeline |
| Source | `borrower_market_data` | borrower × as_of_date | Equity price, promoter pledge |
| Source | `credit_ratings` | rating action | Rating, notch, outlook/watch, action, rationale text and tone |
| Source | `instrument_market_data` | instrument × as_of_date | Price, YTM, spread, duration, collateral cover, liquidity |
| Source | `borrower_events` | event | Insolvency/legal case, auditor resignation, delayed filing, CFO/key management exit, … |
| Source | `news_sentiment` | article | News sentiment score (loaded, but not used as a feature) |
| Source | `sector_metrics` | sector × as_of_date | Sector default rate, downgrade/upgrade ratio, regulation, input prices |
| Source | `macro_indicators` | as_of_date | Rates, inflation, liquidity, spreads, growth, flows, FX |
| Source | `fund_metrics` | fund × as_of_date | Fund liquidity, investor concentration, flows, duration, YTM, expenses |
| Source | `fund_holdings` | fund × instrument × as_of_date | Holdings, from which concentration and exposures are derived |
| Labels | `default_events` | default | Business-approved, reconciled defaults; source of `default_3m` |
| ML | `borrower_snapshots` | borrower × as_of_date | Point-in-time observation rows plus the `default_3m` label |
| ML | `feature_values` | snapshot × feature_version | Feature vector (JSON) |
| ML | `scorecard_results` | snapshot × scorecard_version | Expert score, band, per-factor points |
| ML | `model_versions` | model × version | Trained models, MLflow run, calibration, champion flag, metrics |
| ML | `scoring_runs` | run | Batch score-all runs |
| ML | `predictions` | run × borrower | PD 3m, scorecard score, band, rank, top three SHAP reasons, model and feature versions |
| ML | `pipeline_runs` | run | One row per pipeline execution (snapshot build): status, timing, summary stats, error |

## Features used by the model (feature version v3)

23 features, each a trend or a red flag. Everything else in the factor catalog below is stored but not used.

| Group | Features |
|---|---|
| Financial | is_lender, debt_to_ebitda, interest_coverage, st_debt_to_cash, cfo_to_ebitda, revenue_growth_yoy, ebitda_margin_trend |
| Lender only | gross_npa, capital_adequacy, alm_gap_1y, st_wholesale_funding |
| Market | promoter_pledged, equity_drawdown_3m |
| Rating | credit_rating, rating_change_12m, rating_outlook_negative |
| Bond spread | spread_over_gsec, spread_change_1m |
| Events | insolvency_legal_case, auditor_red_flag, delayed_filing, cfo_key_mgmt_exit |
| Sector | sector_default_rate |

Not used since v3: the 10 macro factors, rating rationale tone, related-party share of revenue, bond structure (collateral cover,
duration, residual maturity, trading frequency, bid-ask, call/put, seniority), three sector items (downgrade/upgrade ratio,
regulatory change, input prices) and the missing-value flags. News sentiment has not been used since v2.

## Factor mapping (original catalog)

`derived:` factors are calculated in the ML feature pipeline from the stored raw values.

### Borrower

| Code | Term | Weight | Direction | Red flag | Applies to | Source |
|---|---|---|---|---|---|---|
| `debt_to_ebitda` | Debt / EBITDA (x) | 9 | higher_is_riskier | 4.5 | all | `financial_statements`: total_debt / trailing-4-quarter EBITDA |
| `interest_coverage` | Interest coverage ratio (x) | 9 | lower_is_riskier | 1.5 | all | `financial_statements`: trailing-4-quarter EBIT / interest_expense |
| `st_debt_to_cash` | Short-term debt due in 12 months / cash (x) | 9 | higher_is_riskier | 1.0 | all | `financial_statements`: short_term_debt / cash |
| `cfo_to_ebitda` | Cash flow from operations / EBITDA (pct) | 8 | lower_is_riskier |  | all | `financial_statements`: trailing-4-quarter cfo / EBITDA |
| `promoter_pledged` | Promoter shares pledged (pct) | 8 | higher_is_riskier | 25 | all | `borrower_market_data.promoter_pledged_pct` |
| `auditor_red_flag` | Auditor resignation / qualified opinion (flag) | 8 | flag | 1 | all | `borrower_events[auditor_resignation] OR financial_statements.auditor_qualified_opinion` |
| `related_party_pct_revenue` | Related-party transactions (% of revenue) (pct) | 6 | higher_is_riskier |  | all | `financial_statements`: related_party_revenue / revenue |
| `ebitda_margin_trend` | EBITDA margin trend (pct) | 6 | lower_is_riskier |  | all | `derived: ebitda_margin_pct(latest) - ebitda_margin_pct(prior year)` |
| `revenue_growth_yoy` | Revenue growth YoY (pct) | 5 | lower_is_riskier | 0 | all | `financial_statements`: revenue vs same quarter a year earlier |
| `equity_drawdown_3m` | Equity price drawdown (3 months) (pct) | 7 | lower_is_riskier |  | all | `derived: equity_price / max(equity_price over 3m) - 1` |
| `gross_npa` | Gross NPA (pct) | 8 | higher_is_riskier |  | lender | `financial_statements`: gross_npa_amount / gross_advances |
| `capital_adequacy` | Capital adequacy (pct) | 7 | lower_is_riskier |  | lender | `financial_statements`: capital_funds / risk_weighted_assets |
| `alm_gap_1y` | Asset-liability gap, under 1 year (pct) | 9 | lower_is_riskier | 0 | lender | `financial_statements`: alm_gap_1y_amount / total_assets |
| `st_wholesale_funding` | Short-term wholesale funding share (pct) | 8 | higher_is_riskier |  | lender | `financial_statements`: st_wholesale_borrowings / total_borrowings |

### Instrument

| Code | Term | Weight | Direction | Red flag | Applies to | Source |
|---|---|---|---|---|---|---|
| `credit_rating` | Credit rating (notch) | 8 | higher_is_riskier |  | all | `credit_ratings.rating_notch` |
| `rating_outlook` | Rating outlook / watch (flag) | 7 | flag | 1 | all | `credit_ratings.outlook, credit_ratings.watch` |
| `rating_change_12m` | Rating change (last 12 months) (notches) | 8 | lower_is_riskier | -1 | all | `derived: rating_notch(12m ago) - rating_notch(now)  (negative = downgrade)` |
| `spread_over_gsec` | Spread over govt bond (bps) | 8 | higher_is_riskier |  | all | `instrument_market_data.spread_bps` |
| `spread_change_1m` | Spread change (1 month) (bps) | 7 | higher_is_riskier |  | all | `derived: spread_bps(now) - spread_bps(1m ago)` |
| `seniority_security` | Seniority / security (flag) | 6 | flag |  | all | `instruments.seniority, instruments.is_secured` |
| `collateral_cover` | Collateral cover (x) | 6 | lower_is_riskier | 1.0 | all | `instrument_market_data.collateral_cover` |
| `modified_duration` | Modified duration (years) | 8 | higher_is_riskier |  | all | `instrument_market_data.modified_duration` |
| `residual_maturity` | Residual maturity (years) | 6 | higher_is_riskier |  | all | `derived: (instruments.maturity_date - as_of_date) / 365` |
| `trading_frequency` | Trading frequency (days/month) | 7 | lower_is_riskier |  | all | `instrument_market_data.trading_days_per_month` |
| `bid_ask_spread` | Bid-ask spread (bps) | 6 | higher_is_riskier |  | all | `instrument_market_data.bid_ask_bps` |
| `call_put_option` | Call / put option (flag) | 4 | flag |  | all | `instruments.call_date, instruments.put_date` |

### Fund

| Code | Term | Weight | Direction | Red flag | Applies to | Source |
|---|---|---|---|---|---|---|
| `liquid_assets` | Liquid assets (cash, T-bills, govt bonds) (pct) | 9 | lower_is_riskier |  | all | `fund_metrics.liquid_assets_pct` |
| `top10_investor_share` | Top 10 investors' share of AUM (pct) | 9 | higher_is_riskier |  | all | `fund_metrics.top10_investor_pct` |
| `net_flows_1m` | Net flows (1 month) (pct) | 8 | lower_is_riskier |  | all | `fund_metrics.net_flows_1m_pct` |
| `corporate_investor_share` | Corporate / institutional investor share (pct) | 7 | higher_is_riskier |  | all | `fund_metrics.corporate_investor_pct` |
| `portfolio_modified_duration` | Portfolio modified duration (years) | 8 | higher_is_riskier |  | all | `fund_metrics.modified_duration` |
| `top10_issuer_concentration` | Top 10 issuer concentration (pct) | 8 | higher_is_riskier |  | all | `derived: sum of top 10 issuer weights from fund_holdings` |
| `single_group_exposure` | Single group exposure (pct) | 8 | higher_is_riskier |  | all | `derived: max issuer_group weight from fund_holdings + borrowers` |
| `holdings_below_aa` | Holdings rated below AA (pct) | 8 | higher_is_riskier |  | all | `derived: weight of fund_holdings with rating below AA` |
| `ytm_vs_peers` | Portfolio YTM vs category peers (pct) | 6 | higher_is_riskier |  | all | `derived: fund_metrics.ytm_pct - fund_metrics.peer_category_ytm_pct` |
| `expense_ratio` | Expense ratio (pct) | 3 | higher_is_riskier |  | all | `fund_metrics.expense_ratio_pct` |

### Macro

| Code | Term | Weight | Direction | Red flag | Applies to | Source |
|---|---|---|---|---|---|---|
| `policy_rate` | Policy rate and expected direction (pct) | 9 | higher_is_riskier |  | all | `macro_indicators.policy_rate_pct, macro_indicators.policy_bias` |
| `cpi_inflation` | CPI inflation (pct) | 8 | higher_is_riskier |  | all | `macro_indicators.cpi_inflation_pct` |
| `gsec_10y_yield` | 10-year govt bond yield (pct) | 8 | higher_is_riskier |  | all | `macro_indicators.gsec_10y_yield_pct` |
| `system_liquidity` | System banking liquidity (flag) | 7 | flag |  | all | `macro_indicators.system_liquidity, macro_indicators.system_liquidity_amount` |
| `aa_aaa_spread` | Market AA-AAA spread (bps) | 7 | higher_is_riskier |  | all | `macro_indicators.aa_aaa_spread_bps` |
| `yield_curve_slope` | Yield curve slope (10Y - 1Y) (bps) | 6 | lower_is_riskier | 0 | all | `derived: (gsec_10y_yield_pct - gsec_1y_yield_pct) * 100` |
| `gdp_growth` | GDP growth (pct) | 5 | lower_is_riskier |  | all | `macro_indicators.gdp_growth_pct` |
| `foreign_debt_flows` | Foreign flows into debt (amount) | 5 | lower_is_riskier | 0 | all | `macro_indicators.foreign_debt_flows` |
| `govt_borrowing_vs_expectation` | Govt borrowing vs expectation (flag) | 5 | flag |  | all | `macro_indicators.govt_borrowing_vs_expectation` |
| `fx_change_3m` | Currency move (3 months) (pct) | 4 | lower_is_riskier |  | all | `macro_indicators.fx_change_3m_pct` |

### Sector

| Code | Term | Weight | Direction | Red flag | Applies to | Source |
|---|---|---|---|---|---|---|
| `sector_default_rate` | Sector default rate (trailing) (pct) | 7 | higher_is_riskier |  | all | `sector_metrics.default_rate_trailing_pct` |
| `sector_downgrade_upgrade_ratio` | Sector downgrade-to-upgrade ratio (ratio) | 6 | higher_is_riskier | 1.0 | all | `sector_metrics.downgrade_upgrade_ratio` |
| `adverse_regulatory_change` | Adverse regulatory change (flag) | 6 | flag | 1 | all | `sector_metrics.adverse_regulatory_change` |
| `key_input_price_change` | Key input / commodity price change (pct) | 5 | higher_is_riskier |  | all | `sector_metrics.key_input_price_change_pct` |

### Event

| Code | Term | Weight | Direction | Red flag | Applies to | Source |
|---|---|---|---|---|---|---|
| `insolvency_legal_case` | Insolvency / legal case filed (flag) | 9 | flag | 1 | all | `borrower_events[insolvency_filing, legal_case]` |
| `delayed_filing` | Delayed financial filing (days) | 7 | higher_is_riskier | 0 | all | `borrower_events[delayed_filing].days_late` |
| `news_sentiment` | News sentiment score (score) | 6 | lower_is_riskier |  | all | `(not used since feature v2) derived: avg news_sentiment.sentiment_score over trailing window` |
| `rating_rationale_tone` | Tone shift in rating rationale (score) | 6 | lower_is_riskier |  | all | `credit_ratings.rationale_tone_score (change vs previous action)` |
| `cfo_key_mgmt_exit` | CFO / key management exit (flag) | 6 | flag | 1 | all | `borrower_events[cfo_exit, key_mgmt_exit]` |

## Model storage notes

- `model_versions.artifact_path`: the saved model bundle (model, calibrator, feature list), relative to the project root, under `artifacts/models/` (git-ignored). One row per trained model per training run; `name` is `pd3m-logistic` or `pd3m-xgboost`, `version` counts runs, exactly one row has `is_champion = true`.
- `predictions.model_version` is `<name>-v<version>` (for example `pd3m-xgboost-v4`); `top_reasons` is a JSON list of `{feature, value, shap, text}`.
- `pipeline_runs.pipeline` is one of `snapshots`, `features`, `train`, `score`.


## Raw figures versus ratios

Companies report amounts, not ratios, so `financial_statements` stores amounts (USD millions; the dashboard shows them as M, or B from 1,000)
and the ML pipeline derives every ratio in one place, `ml/borrower_risk_ml/features/ratios.py`:

- Flows (EBITDA, EBIT, interest, operating cash flow) use the trailing four quarters; with a shorter history the quarters
  available are scaled up to a year. Debt, cash and other balance-sheet items use the quarter end.
- A ratio is blank when its denominator is missing or not positive.
- Revenue growth compares with the same quarter a year earlier, so it is blank for a borrower's first four quarters.
- Each derived row keeps the `available_date` of its own quarter and uses only that quarter and earlier ones.

The sample data was first loaded as ratios; `python -m borrower_risk_ml.data.backfill_raw_financials` rebuilt synthetic raw
figures from them (the derived ratios match the originals closely; interest coverage and cash-flow ratios differ a little
because they now use four quarters).
