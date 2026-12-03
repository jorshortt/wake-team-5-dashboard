"""Issue #14: the top 5 vendors in a county and the Screen 2 tile figures.

Each figure is checked against an independent SQL answer written here, which
finds the county through the county table instead of joining it the way the
code under test does.
"""

import pytest

from dashboard import metrics
from dashboard.metrics import read_sql

LATEST = "Latest year"
ALL_DATA = "All available data"
DIAGEO = "260"


def test_ac5_top5_vendors_polk(engine):
    top = metrics.top_vendors(engine, LATEST, "POLK")
    assert len(top) == 5
    assert list(top["vendor_name"]) == [
        "DIAGEO AMERICAS",
        "SAZERAC COMPANY  INC",
        "FIFTH GENERATION DISTILLED SPIRITS, INC.",
        "PERNOD RICARD USA",
        "JIM BEAM BRANDS",
    ]
    assert [round(float(v), 2) for v in top["revenue"]] == [
        19789950.42,
        16271590.58,
        7384110.02,
        6516936.66,
        6146462.00,
    ]


INDEPENDENT_VENDOR_TOTALS = """
    SELECT s.vendor_number, SUM(s.sale_dollars) AS revenue
    FROM sales s
    WHERE s.ordered_on BETWEEN :start AND :end
      AND s.store_no IN (
            SELECT st.store_no FROM store st
            WHERE st.county_fips = (SELECT county_fips FROM county WHERE county_name = :county))
    GROUP BY s.vendor_number
    ORDER BY revenue DESC
"""


@pytest.mark.parametrize(
    "period, county, start, end",
    [
        (LATEST, "POLK", "2025-10-01", "2026-09-30"),
        (LATEST, "LINN", "2025-10-01", "2026-09-30"),
        (ALL_DATA, "SCOTT", "2023-01-02", "2026-09-30"),
    ],
)
def test_ac5_vendor_revenue_reconciles(engine, period, county, start, end):
    on_screen = metrics.top_vendors(engine, period, county, limit=1000)
    expected = read_sql(
        engine, INDEPENDENT_VENDOR_TOTALS, {"start": start, "end": end, "county": county}
    )
    assert len(on_screen) == len(expected)
    shown = {str(r.vendor_number): round(float(r.revenue), 2) for r in on_screen.itertuples()}
    for row in expected.itertuples():
        assert shown[str(row.vendor_number)] == round(float(row.revenue), 2)
    # the default list is the five highest of those
    top5 = metrics.top_vendors(engine, period, county)
    assert [str(v) for v in top5["vendor_number"]] == [str(v) for v in expected["vendor_number"][:5]]


def test_ac15_vendor_tiles(engine):
    t = metrics.vendor_tiles(engine, LATEST, "POLK").iloc[0]
    assert round(float(t["top5_avg_revenue"]), 2) == 11221809.94
    assert round(float(t["top_vendor_revenue"]), 2) == 19789950.42
    assert round(float(t["top5_revenue"]), 2) == 56109049.68
    assert round(float(t["county_revenue"]), 2) == 97921341.59
    assert round(float(t["top5_share"]) * 100, 1) == 57.3
    assert round(float(t["prior_top5_share"]) * 100, 1) == 54.4
    # with no vendor chosen, the tile follows the county's top vendor
    assert t["vendor_name"] == "DIAGEO AMERICAS"
    assert round(float(t["vendor_revenue"]), 2) == 19789950.42
    assert round(float(t["prior_vendor_revenue"]), 2) == 20248687.54
    assert round(float(t["vendor_change_pct"]) * 100, 1) == -2.3


def test_ac15_vendor_tiles_chosen_vendor(engine):
    t = metrics.vendor_tiles(engine, LATEST, "POLK", vendor_number=DIAGEO).iloc[0]
    assert t["vendor_name"] == "DIAGEO AMERICAS"
    assert round(float(t["vendor_revenue"]), 2) == 19789950.42


INDEPENDENT_TILE_TOTALS = """
    SELECT SUM(sale_dollars) AS revenue
    FROM sales
    WHERE ordered_on BETWEEN :start AND :end
      AND store_no IN (
            SELECT store_no FROM store
            WHERE county_fips = (SELECT county_fips FROM county WHERE county_name = :county))
"""


def test_ac15_county_revenue_reconciles(engine):
    expected = read_sql(
        engine,
        INDEPENDENT_TILE_TOTALS,
        {"start": "2025-10-01", "end": "2026-09-30", "county": "POLK"},
    ).iloc[0]["revenue"]
    prior = read_sql(
        engine,
        INDEPENDENT_TILE_TOTALS,
        {"start": "2024-10-01", "end": "2025-09-30", "county": "POLK"},
    ).iloc[0]["revenue"]
    t = metrics.vendor_tiles(engine, LATEST, "POLK").iloc[0]
    assert round(float(t["county_revenue"]), 2) == round(float(expected), 2)
    assert round(float(t["prior_county_revenue"]), 2) == round(float(prior), 2)
