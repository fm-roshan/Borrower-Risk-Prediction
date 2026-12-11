import pandas as pd
import pytest

from borrower_risk_ml.config import load_config
from borrower_risk_ml.labels.default_events import first_default_per_borrower, identify_default_events


@pytest.fixture
def definition():
    return load_config("default_definition")


def _events(rows):
    return pd.DataFrame(rows, columns=["event_id", "borrower_id", "event_type", "event_date", "available_date"]).astype(
        {"event_date": "datetime64[ns]", "available_date": "datetime64[ns]"}
    )


def _ratings(rows):
    return pd.DataFrame(
        rows, columns=["rating_id", "borrower_id", "rating_notch", "action_type", "action_date", "available_date"]
    ).astype({"action_date": "datetime64[ns]", "available_date": "datetime64[ns]"})


def test_only_qualifying_events_are_kept(definition):
    ev = _events([
        (1, 1, "payment_default", "2025-03-01", "2025-03-02"),
        (2, 1, "cfo_exit", "2025-01-01", "2025-01-01"),          # not a default
        (3, 2, "insolvency_filing", "2025-04-01", "2025-04-02"),  # counts as bankruptcy
        (4, 3, "delayed_filing", "2025-04-01", "2025-04-01"),     # not a default
    ])
    out = identify_default_events(ev, _ratings([]), definition)
    assert sorted(out["borrower_id"]) == [1, 2]
    assert out.set_index("borrower_id").loc[2, "default_type"] == "bankruptcy"


def test_rating_d_counts_by_notch_or_action(definition):
    rt = _ratings([
        (1, 1, 18, "default", "2025-05-01", "2025-05-01"),
        (2, 2, 18, "downgrade", "2025-05-01", "2025-05-01"),   # D by notch
        (3, 3, 17, "downgrade", "2025-05-01", "2025-05-01"),   # C: not a default
    ])
    out = identify_default_events(_events([]), rt, definition)
    assert sorted(out["borrower_id"]) == [1, 2]
    assert set(out["default_type"]) == {"rating_d"}


def test_first_default_is_the_earliest_event(definition):
    ev = _events([
        (1, 1, "payment_default", "2025-03-20", "2025-03-21"),
        (2, 1, "insolvency_filing", "2025-03-01", "2025-03-02"),
    ])
    first = first_default_per_borrower(identify_default_events(ev, _ratings([]), definition))
    assert len(first) == 1
    assert first.loc[0, "default_date"] == pd.Timestamp("2025-03-01")
