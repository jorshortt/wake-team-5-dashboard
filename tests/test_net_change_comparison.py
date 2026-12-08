"""Issue #50: Screen 4's Net $ change tile is compared with the change across all stores.

The listed stores' figures come from the independent SQL in test_screen_growth.
The all-stores figures are added up straight from the sales table, with no
joins and half-open dates, unlike the query in dashboard/metrics.
"""

from streamlit.testing.v1 import AppTest

from dashboard import metrics
from dashboard.metrics import read_sql

from test_screen_growth import APP, ELIGIBLE
from test_screen_vendors import _tiles

NOTE = "-0.4%; all Iowa stores +0.7% vs Q2 2026"

ALL_STORES = """
    SELECT SUM(s.sale_dollars) FILTER (WHERE s.ordered_on >= DATE '2026-07-01') AS cur,
           SUM(s.sale_dollars) FILTER (WHERE s.ordered_on < DATE '2026-07-01') AS prev
    FROM sales s
    WHERE s.ordered_on >= DATE '2026-04-01' AND s.ordered_on < DATE '2026-10-01'
"""
ONE_COUNTY = ALL_STORES + """
      AND s.store_no IN (SELECT st.store_no FROM store st
                         WHERE st.county_fips = (SELECT county_fips FROM county
                                                 WHERE county_name = :county))
"""


def _change(engine, sql, params=None) -> float:
    row = read_sql(engine, sql, params).iloc[0]
    return (float(row["cur"]) - float(row["prev"])) / float(row["prev"])


def test_listed_stores_percent_reconciles(engine):
    stores = read_sql(engine, ELIGIBLE)
    stores[["pct", "prev", "dollars"]] = stores[["pct", "prev", "dollars"]].astype(float)
    listed = [stores[stores["pct"] > 0].sort_values(["pct", "store_no"], ascending=[False, True]).head(10),
              stores[stores["pct"] < 0].sort_values(["pct", "store_no"], ascending=[True, True]).head(10)]
    expected = sum(x["dollars"].sum() for x in listed) / sum(x["prev"].sum() for x in listed)
    res = metrics.quarterly_change(engine, "Latest year", "Q3 2026")
    assert round(res["net_pct_change"], 6) == round(expected, 6)
    assert round(res["net_pct_change"] * 100, 1) == -0.4


def test_all_stores_percent_reconciles(engine):
    res = metrics.quarterly_change(engine, "Latest year", "Q3 2026")
    assert round(res["all_stores_pct_change"], 6) == round(_change(engine, ALL_STORES), 6)
    assert round(res["all_stores_pct_change"] * 100, 1) == 0.7


def test_county_percent_reconciles(engine):
    res = metrics.quarterly_change(engine, "Latest year", "Q3 2026", "POLK")
    expected = _change(engine, ONE_COUNTY, {"county": "POLK"})
    assert round(res["all_stores_pct_change"], 6) == round(expected, 6)


def test_ac19_net_change_tile_shows_its_comparison(engine):
    app = AppTest.from_file(str(APP), default_timeout=120).run()
    app._page_hash = next(h for h, info in app._registered_pages.items()
                          if info.get("url_pathname") == "growth")
    app.run()
    tile = _tiles(app, "-$2,681")[0]
    assert tile.label == "Net $ change, listed stores"
    assert tile.delta == NOTE
