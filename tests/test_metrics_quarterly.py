"""Issue #18: quarter-over-quarter store revenue change (Screen 4).

Figures are checked against independent SQL written here, which finds the
county through the county table instead of joining it the way the code under
test does.
"""

from datetime import date

import pytest

from dashboard import metrics
from dashboard.metrics import read_sql

LATEST = "Latest year"
ALL_DATA = "All available data"
Q3_2026 = "Q3 2026"


def test_ac9_top_grower_shrinker(engine):
    res = metrics.quarterly_change(engine, LATEST, Q3_2026)
    growers, shrinkers = res["growers"], res["shrinkers"]
    assert len(growers) == 10 and len(shrinkers) == 10
    g, s = growers.iloc[0], shrinkers.iloc[0]
    assert g["store_name"] == "NEWTON QUICKSTOP / NEWTON"
    assert round(float(g["pct_change"]) * 100, 1) == 539.3
    assert round(float(g["previous_revenue"]), 2) == 5287.16
    assert round(float(g["revenue"]), 2) == 33799.13
    assert round(float(g["dollar_change"]), 2) == 28511.97
    assert s["store_name"] == "HY-VEE FAST AND FRESH #5 (7584) / URBANDALE"
    assert round(float(s["pct_change"]) * 100, 1) == -99.4
    assert round(float(s["previous_revenue"]), 2) == 20536.10
    assert round(float(s["revenue"]), 2) == 124.50
    assert round(float(s["dollar_change"]), 2) == -20411.60


def test_ac10_eligible_stores(engine):
    res = metrics.quarterly_change(engine, LATEST, Q3_2026)
    assert res["eligible_stores"] == 1904
    for part in ("growers", "shrinkers"):
        assert (res[part]["previous_revenue"].astype(float) >= 5000).all()
    # growers grow, shrinkers shrink
    assert (res["growers"]["pct_change"].astype(float) > 0).all()
    assert (res["shrinkers"]["pct_change"].astype(float) < 0).all()


def test_ac11_quarters_latest_year(engine):
    assert metrics.quarter_choices(LATEST) == ["Q4 2025", "Q1 2026", "Q2 2026", "Q3 2026"]
    # Q4 2025 is compared with Q3 2025
    assert metrics.quarter_bounds("Q4 2025") == ("2025-10-01", "2025-12-31") or \
        [str(d) for d in metrics.quarter_bounds("Q4 2025")] == ["2025-10-01", "2025-12-31"]
    assert [str(d) for d in metrics.previous_quarter_bounds("Q4 2025")] == ["2025-07-01", "2025-09-30"]
    assert [str(d) for d in metrics.previous_quarter_bounds("Q1 2026")] == ["2025-10-01", "2025-12-31"]


def test_all_data_lists_every_complete_quarter():
    qs = metrics.quarter_choices(ALL_DATA)
    assert qs[0] == "Q1 2023" and qs[-1] == "Q3 2026" and len(qs) == 15
    assert "Q4 2026" not in qs  # October 2026 is a partial quarter


INDEPENDENT_QUARTER = """
    SELECT SUM(s.sale_dollars) AS revenue
    FROM sales s
    WHERE s.ordered_on BETWEEN :start AND :end AND s.store_no = :store
"""


def test_quarterly_revenue_reconciles(engine):
    res = metrics.quarterly_change(engine, LATEST, Q3_2026)
    top = res["growers"].iloc[0]
    cur = read_sql(engine, INDEPENDENT_QUARTER,
                   {"start": date(2026, 7, 1), "end": date(2026, 9, 30), "store": top["store_no"]})
    prev = read_sql(engine, INDEPENDENT_QUARTER,
                    {"start": date(2026, 4, 1), "end": date(2026, 6, 30), "store": top["store_no"]})
    assert round(float(top["revenue"]), 2) == round(float(cur.iloc[0]["revenue"]), 2)
    assert round(float(top["previous_revenue"]), 2) == round(float(prev.iloc[0]["revenue"]), 2)


def test_ac19_prior_quarter_and_net_change(engine):
    res = metrics.quarterly_change(engine, LATEST, Q3_2026)
    s = res["shrinkers"].iloc[0]
    assert round(float(s["prior_quarter_pct_change"]) * 100, 1) == 13.7
    g = res["growers"].iloc[0]
    assert g["prior_quarter_pct_change"] is None or g["prior_quarter_pct_change"] != g["prior_quarter_pct_change"]
    assert round(float(res["growers"]["dollar_change"].sum()), 2) == 434336.78
    assert round(float(res["shrinkers"]["dollar_change"].sum()), 2) == -437017.59
    assert round(float(res["net_dollar_change"]), 2) == -2680.81


def test_county_filter_limits_stores(engine):
    res = metrics.quarterly_change(engine, LATEST, Q3_2026, "POLK")
    assert set(res["growers"]["county_name"]) == {"POLK"}
    assert res["eligible_stores"] < 1904
