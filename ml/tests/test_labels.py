import pandas as pd

from borrower_risk_ml.labels.labels import build_default_3m

DATA_END = pd.Timestamp("2025-12-31")


def _label(as_of, default_date=None):
    snaps = pd.DataFrame({"borrower_id": [1], "as_of_date": [pd.Timestamp(as_of)]})
    first = pd.DataFrame(
        {"borrower_id": [1] if default_date else [], "default_date": [pd.Timestamp(default_date)] if default_date else []}
    ).astype({"default_date": "datetime64[ns]"})
    return build_default_3m(snaps, first, DATA_END).iloc[0]


def test_default_inside_window_is_positive():
    assert _label("2025-01-31", "2025-03-15")["default_3m"] == True  # noqa: E712


def test_window_end_is_inclusive_and_start_exclusive():
    assert _label("2025-01-31", "2025-04-30")["default_3m"] == True   # exactly as_of + 3 months  # noqa: E712
    assert _label("2025-01-31", "2025-05-01")["default_3m"] == False  # one day after the window  # noqa: E712


def test_default_after_window_is_negative():
    assert _label("2025-01-31", "2025-09-01")["default_3m"] == False  # noqa: E712


def test_no_default_is_negative_when_window_observed():
    assert _label("2025-06-30")["default_3m"] == False  # noqa: E712


def test_window_not_fully_observed_is_unlabelled():
    row = _label("2025-11-30")  # window ends 2026-02-28, after DATA_END
    assert pd.isna(row["default_3m"])


def test_already_defaulted_is_flagged_and_positive():
    row = _label("2025-06-30", "2025-02-01")
    assert row["already_in_default"] == True and row["default_3m"] == True  # noqa: E712
    assert _label("2025-01-31", "2025-03-15")["already_in_default"] == False  # noqa: E712


def test_borrower_without_default_has_no_default_date():
    assert pd.isna(_label("2025-06-30")["default_date"])
