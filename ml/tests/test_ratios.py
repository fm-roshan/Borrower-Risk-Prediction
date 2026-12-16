import numpy as np
import pandas as pd

from borrower_risk_ml.features import ratios


def _raw(n=6, **over):
    q = pd.date_range("2025-03-31", periods=n, freq="QE")
    df = pd.DataFrame({"borrower_id": 1, "period_end_date": q, "available_date": q + pd.Timedelta(days=45),
                       "revenue": [1000.0 + 100 * i for i in range(n)], "ebitda": 200.0, "ebit": 160.0,
                       "interest_expense": 40.0, "cfo": 150.0, "total_debt": 2400.0, "short_term_debt": 300.0, "cash": 600.0,
                       "related_party_revenue": 50.0})
    for k, v in over.items():
        df[k] = v
    return df


def test_ratios_from_raw_figures():
    out = ratios.derive(_raw())
    last = out.iloc[-1]
    assert last["debt_to_ebitda"] == 2400 / 800          # four quarters of EBITDA
    assert last["interest_coverage"] == 640 / 160        # EBIT / interest, four quarters
    assert last["st_debt_to_cash"] == 0.5
    assert np.isclose(last["cfo_to_ebitda_pct"], 75.0)
    assert np.isclose(last["ebitda_margin_pct"], 200 / 1500 * 100)
    assert np.isclose(last["related_party_pct_revenue"], 50 / 1500 * 100)


def test_short_history_is_annualised_and_growth_needs_a_year():
    out = ratios.derive(_raw())
    assert out.loc[0, "debt_to_ebitda"] == 2400 / 800    # one quarter x 4
    assert out["revenue_growth_yoy_pct"].iloc[:4].isna().all()
    assert np.isclose(out.loc[4, "revenue_growth_yoy_pct"], (1400 / 1000 - 1) * 100)


def test_blank_when_denominator_missing_or_not_positive():
    out = ratios.derive(_raw(ebitda=-10.0))
    assert out["debt_to_ebitda"].isna().all() and out["cfo_to_ebitda_pct"].isna().all()
    assert ratios.derive(_raw(total_debt=np.nan))["debt_to_ebitda"].isna().all()
    assert ratios.derive(_raw(revenue=0.0))["ebitda_margin_pct"].isna().all()


def test_lender_ratios_and_point_in_time_dates():
    raw = _raw(n=2, gross_advances=1000.0, gross_npa_amount=30.0, capital_funds=180.0, risk_weighted_assets=1000.0,
               total_assets=2000.0, alm_gap_1y_amount=-100.0, st_wholesale_borrowings=300.0, total_borrowings=1200.0)
    out = ratios.derive(raw)
    last = out.iloc[-1]
    assert (last["gross_npa_pct"], last["capital_adequacy_pct"], last["alm_gap_1y_pct"]) == (3.0, 18.0, -5.0)
    assert last["st_wholesale_funding_pct"] == 25.0
    assert (out["available_date"] == raw["available_date"]).all()  # each row keeps its own quarter's filing date


def test_ttm_never_uses_a_later_quarter():
    a = ratios.derive(_raw(n=5))
    b = ratios.derive(_raw(n=6, ebitda=[200.0] * 5 + [9999.0]))
    assert a["debt_to_ebitda"].tolist() == b["debt_to_ebitda"].iloc[:5].tolist()


def test_empty_input():
    out = ratios.derive(_raw(n=1).iloc[0:0])
    assert out.empty and "debt_to_ebitda" in out.columns
