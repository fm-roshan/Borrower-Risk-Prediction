from borrower_risk_ml.data import seed_demo_scenarios as demo
from borrower_risk_ml.features import ratios


def test_scenarios_are_consistent():
    assert len({s["code"] for s in demo.SCENARIOS}) == len(demo.SCENARIOS) == 8
    assert len({s["name"] for s in demo.SCENARIOS}) == 8
    for s in demo.SCENARIOS:
        assert all(r[1] in demo.NOTCH for r in s["ratings"]), s["code"]
        assert len(s["audit"]) == 8
        # insolvency / payment-default events would make the borrower "already in default" and drop it from the ranking
        assert not {"insolvency_filing", "payment_default"} & {e[1] for e in s["events"]}, s["code"]


def test_ratio_story_round_trips_through_raw_figures():
    sc = demo.SCENARIOS[0]
    frame = demo.ratio_frame(sc, 99)
    raw = demo.build_raw(frame, __import__("pandas").DataFrame({"id": [99], "is_lender": [False]}))
    out = ratios.derive(raw)
    assert out["debt_to_ebitda"].iloc[-1] > out["debt_to_ebitda"].iloc[0] * 1.5  # leverage spiral survives the conversion
    assert out["revenue_growth_yoy_pct"].iloc[-1] < 0
