# Default Event Definition (v1)

Status: **implemented, pending formal business sign-off.** Config: [ml/configs/default_definition.yaml](../ml/configs/default_definition.yaml).
Code: `ml/borrower_risk_ml/labels/`.

## What counts as a default

A borrower has defaulted at the **earliest** of these events:

| default_type | Source | Rule |
|---|---|---|
| payment_default | `borrower_events` | `event_type = payment_default` |
| bankruptcy | `borrower_events` | `event_type` is `insolvency_filing` or `bankruptcy` |
| distressed_exchange | `borrower_events` | `event_type = distressed_exchange` |
| rating_d | `credit_ratings` | `action_type = default` or `rating_notch >= 18` (D / SD) |

The default date is the event date (`event_date` / `action_date`).
Because an insolvency filing usually comes before the missed payment, the derived date can be up to about 30 days earlier than the recorded one.

## Label: `default_3m`

For a snapshot at `as_of_date`, with a 3-month horizon:

- **1** if the first default falls in `(as_of_date, as_of_date + 3 months]`, or happened on or before `as_of_date` (already in default).
- **0** if there is no default in that window and the whole window lies inside the data (`as_of_date + 3 months <= last period end`).
- **NULL** if there is no default yet but the window is not fully observed. These rows are not used for training.

## Already-defaulted borrowers

Current setting (`exclude_already_defaulted: false`): they stay in `borrower_snapshots`, labelled 1 and marked `is_active = false`, so they are never scored.
**Warning:** these rows are trivially easy to predict and inflate the metrics. Train on `is_active = true` rows, or set the option to `true` to drop them.

## Snapshots

Month-end snapshots. A borrower's first snapshot is the first month-end on or after its first `available_date` of financials. Last snapshot: the last financial period end.
Source data is joined with `available_date <= as_of_date` (`as_of_join`), never by period date.

## Reconciliation (`labels/reconciliation.py`)

Derived defaults (earliest event per borrower) are compared with the `default_events` table, one row per borrower:

| Status | Meaning |
|---|---|
| matched | both exist and the dates are within 45 days |
| date_mismatch | both exist but the dates differ by more than 45 days |
| missing_in_derived | recorded, but the definition did not find it (review the definition) |
| extra_in_derived | found by the definition but not recorded (candidate to add) |

`type_match` is reported separately: a row can be `matched` on date while the types differ.

Current result on the sample data: **10 matched, 0 other, but 8 have a different type.**
For those 8 the earliest event is an insolvency filing (`bankruptcy`) 11 to 26 days before the recorded `payment_default`.
The `default_3m` label uses the earlier date. If the business wants the missed payment to be the default date,
remove `insolvency_filing` from `borrower_events` in the YAML and re-run `build_dataset`.

### Write-back (`--apply`)

| Status | What is written to `default_events` |
|---|---|
| matched | `reconciliation_status = matched`; a note is added when the type differs |
| date_mismatch / missing_in_derived | stays `pending`, with a note explaining the difference |
| extra_in_derived | new row, `reconciliation_status = added`, `is_approved = false` (needs business review) |

## Run

```bash
python -m borrower_risk_ml.pipelines.reconcile_defaults            # report only (dry run)
python -m borrower_risk_ml.pipelines.reconcile_defaults --out r.csv # also save the full report
python -m borrower_risk_ml.pipelines.reconcile_defaults --apply     # write status back to default_events
python -m borrower_risk_ml.pipelines.build_dataset                  # snapshots + default_3m labels
```

Both are safe to re-run.
