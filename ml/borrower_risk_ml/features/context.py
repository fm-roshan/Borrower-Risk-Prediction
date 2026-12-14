"""Sector and macro context features. Macro values are identical for every borrower on a date."""

import pandas as pd

from borrower_risk_ml.features._util import asof, to_float

SECTOR_COLUMNS = ["sector_default_rate", "sector_downgrade_upgrade_ratio", "adverse_regulatory_change", "key_input_price_change"]
MACRO_COLUMNS = ["policy_rate", "cpi_inflation", "gsec_10y_yield", "system_liquidity_deficit", "aa_aaa_spread",
                 "yield_curve_slope", "gdp_growth", "foreign_debt_flows", "govt_borrowing_higher", "fx_change_3m"]


def build_sector(sn: pd.DataFrame, src: dict[str, pd.DataFrame]) -> pd.DataFrame:
    s = asof(sn, src["sector"], ["default_rate_trailing_pct", "downgrade_upgrade_ratio",
                                 "adverse_regulatory_change", "key_input_price_change_pct"], by="sector_id")
    out = pd.DataFrame(index=sn.index)
    out["sector_default_rate"] = s["default_rate_trailing_pct"].astype(float)
    out["sector_downgrade_upgrade_ratio"] = s["downgrade_upgrade_ratio"].astype(float)
    out["adverse_regulatory_change"] = to_float(s["adverse_regulatory_change"])
    out["key_input_price_change"] = s["key_input_price_change_pct"].astype(float)
    return out[SECTOR_COLUMNS]


def build_macro(sn: pd.DataFrame, src: dict[str, pd.DataFrame]) -> pd.DataFrame:
    m = asof(sn, src["macro"], ["policy_rate_pct", "cpi_inflation_pct", "gsec_10y_yield_pct", "gsec_1y_yield_pct",
                                "system_liquidity", "aa_aaa_spread_bps", "gdp_growth_pct", "foreign_debt_flows",
                                "govt_borrowing_vs_expectation", "fx_change_3m_pct"], by=None)
    out = pd.DataFrame(index=sn.index)
    out["policy_rate"] = m["policy_rate_pct"].astype(float)
    out["cpi_inflation"] = m["cpi_inflation_pct"].astype(float)
    out["gsec_10y_yield"] = m["gsec_10y_yield_pct"].astype(float)
    out["system_liquidity_deficit"] = (m["system_liquidity"] == "deficit").astype(float).where(m["system_liquidity"].notna())
    out["aa_aaa_spread"] = m["aa_aaa_spread_bps"].astype(float)
    out["yield_curve_slope"] = ((m["gsec_10y_yield_pct"] - m["gsec_1y_yield_pct"]) * 100).astype(float)
    out["gdp_growth"] = m["gdp_growth_pct"].astype(float)
    out["foreign_debt_flows"] = m["foreign_debt_flows"].astype(float)
    out["govt_borrowing_higher"] = (m["govt_borrowing_vs_expectation"] == "higher").astype(float).where(
        m["govt_borrowing_vs_expectation"].notna())
    out["fx_change_3m"] = m["fx_change_3m_pct"].astype(float)
    return out[MACRO_COLUMNS]
