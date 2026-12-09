"""Issue #24: the County filter on Screens 1 (Best buyers) and 4 (Growth and shrinkage).

AC-3: with Latest year and the filter set to Polk, both Screen 1 lists show only
Polk stores, and the top two by revenue are HY-VEE #3 / BDI / DES MOINES and
CENTRAL CITY 2. The spec also says the filter defaults to all counties, and
that Screen 4 takes the same filter.

The tests open the app the way a viewer does and find the picker in the sidebar
by its label (any sidebar choice box with "county" in its label). Each figure is
checked against independent SQL written here straight from the sales table,
with half-open date ranges (>= first day, < the day after the last), so it does
not share the app's BETWEEN dates. A county's stores come from the store table's
county code, not the app's county join.
"""

import re
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from dashboard.metrics import read_sql

from test_filter_period import _open
from test_screen_best_buyers import _bar_charts, _tile

APP = Path(__file__).resolve().parent.parent / "streamlit_app.py"

LATEST = {"start": "2025-10-01", "next": "2026-10-01"}
# Screen 4 opens on Q3 2026, compared with Q2 2026.
Q3 = {"prev": "2026-04-01", "start": "2026-07-01", "next": "2026-10-01"}

IN_COUNTY = (
    "(CAST(:county AS text) IS NULL OR s.store_no IN (SELECT store_no FROM store "
    "WHERE county_fips = (SELECT county_fips FROM county WHERE county_name = :county)))"
)

# A county's stores, ranked by revenue or units in the Latest year.
COUNTY_TOP = f"""
    SELECT st.store_name, SUM(s.{{measure}}) AS total
    FROM sales s JOIN store st ON st.store_no = s.store_no
    WHERE s.ordered_on >= CAST(:start AS date) AND s.ordered_on < CAST(:next AS date)
      AND {IN_COUNTY}
    GROUP BY s.store_no, st.store_name
    ORDER BY total DESC
    LIMIT 10
"""

# One county's top-10 share of revenue over a half-open date range.
COUNTY_TOP10_SHARE = f"""
    WITH per_store AS (
        SELECT s.store_no, SUM(s.sale_dollars) AS revenue
        FROM sales s
        WHERE s.ordered_on >= CAST(:start AS date) AND s.ordered_on < CAST(:next AS date)
          AND {IN_COUNTY}
        GROUP BY s.store_no
    )
    SELECT (SELECT SUM(revenue) FROM (SELECT revenue FROM per_store ORDER BY revenue DESC LIMIT 10) t)
           / NULLIF(SUM(revenue), 0) AS share
    FROM per_store
"""

COUNTY_STORE_NAMES = """
    SELECT store_name FROM store
    WHERE county_fips = (SELECT county_fips FROM county WHERE county_name = :county)
"""

# Stores Screen 4 can rank: at least $5,000 in the quarter before, and a sale in the quarter.
ELIGIBLE_STORES = f"""
    SELECT COUNT(*) FROM (
        SELECT s.store_no FROM sales s
        WHERE {IN_COUNTY}
        GROUP BY s.store_no
        HAVING SUM(CASE WHEN s.ordered_on >= CAST(:prev AS date) AND s.ordered_on < CAST(:start AS date)
                        THEN s.sale_dollars ELSE 0 END) >= 5000
           AND COUNT(*) FILTER (WHERE s.ordered_on >= CAST(:start AS date)
                                  AND s.ordered_on < CAST(:next AS date)) > 0
    ) eligible
"""


def _county_filter(app):
    """The sidebar's County filter, or a failure naming the filters the sidebar does have."""
    for widget in app.sidebar.selectbox:
        if "county" in (widget.label or "").lower():
            return widget
    shown = [w.label for w in app.sidebar.selectbox]
    pytest.fail(f'No County filter in the sidebar; sidebar filters: {shown}')


def _screen(url_path, county=None):
    """The app on one screen, with the County filter set when a county is given."""
    app = AppTest.from_file(str(APP), default_timeout=120).run()
    assert not app.exception, f"The app raised an error on load: {app.exception}"
    _open(app, url_path)
    if county:
        _county_filter(app).select(county).run()
        assert not app.exception, f"Picking {county} raised an error: {app.exception}"
    return app


def _store_names(labels):
    """Chart labels as store names, in the database's capitals: a repeated name carries "(store 123)" on the chart."""
    return [re.sub(r" \(store \d+\)$", "", label).upper() for label in labels]


def _county_stores(engine, county):
    names = set(read_sql(engine, COUNTY_STORE_NAMES, {"county": county})["store_name"])
    assert names, f"The database has no stores in {county}"
    return names


@pytest.fixture(scope="module")
def screen1_polk(engine):
    return _screen("best-buyers", "Polk")


@pytest.fixture(scope="module")
def screen4_polk(engine):
    return _screen("growth", "Polk")


def test_ac3_polk_filter(engine, screen1_polk):
    revenue, units = _bar_charts(screen1_polk)[:2]
    polk = _county_stores(engine, "POLK")

    # AC-3: the top two by revenue are the spec's two Polk stores, in order.
    assert _store_names(revenue[0][:2]) == ["HY-VEE #3 / BDI / DES MOINES", "CENTRAL CITY 2"]

    # AC-3: both lists show only Polk stores.
    assert set(_store_names(revenue[0])) <= polk, "The revenue list has a store outside Polk"
    assert set(_store_names(units[0])) <= polk, "The units list has a store outside Polk"

    # Reconciliation: each list equals an independent Polk top 10.
    for (labels, values), measure in ((revenue, "sale_dollars"), (units, "bottles_sold")):
        independent = read_sql(engine, COUNTY_TOP.format(measure=measure), {**LATEST, "county": "POLK"})
        assert _store_names(labels) == list(independent["store_name"])
        assert [round(float(v), 2) for v in values] == [round(float(v), 2) for v in independent["total"]]


@pytest.mark.parametrize("url_path", ["best-buyers", "growth"])
def test_ac3_all_counties_is_the_default(engine, url_path):
    app = _screen(url_path)
    county = _county_filter(app)
    assert "all" in str(county.value).lower(), f"The County filter opens on {county.value!r}, not all counties"
    if url_path == "best-buyers":
        # Left alone, Screen 1 still shows AC-1's all-county leaders.
        assert _store_names(_bar_charts(app)[0][0][:3]) == [
            "HY-VEE #3 / BDI / DES MOINES",
            "CENTRAL CITY 2",
            "ANOTHER ROUND / DEWITT",
        ]


@pytest.mark.parametrize("county", ["Johnson"])
def test_ac3_top_store_in_county_reconciles(engine, county):
    app = _screen("best-buyers", county)
    independent = read_sql(
        engine, COUNTY_TOP.format(measure="sale_dollars"), {**LATEST, "county": county.upper()}
    )
    top_store, top_revenue = independent.iloc[0]["store_name"], float(independent.iloc[0]["total"])

    # The best-buyer headline names the county's own top store, and the tile shows its revenue.
    labels, _ = _bar_charts(app)[0]
    assert _store_names(labels)[0] == top_store
    assert any(top_store in s.value.upper() for s in app.subheader), (
        f"No headline names {top_store}; headlines: {[s.value for s in app.subheader]}"
    )
    _tile(app, f"${top_revenue:,.0f}")


def test_ac3_screen4_polk_filter(engine, screen4_polk):
    growers, shrinkers = _bar_charts(screen4_polk)[:2]
    polk = _county_stores(engine, "POLK")

    # Screen 4 takes the same filter: every grower and shrinker is a Polk store.
    assert set(_store_names(growers[0])) <= polk, "A grower is outside Polk"
    assert set(_store_names(shrinkers[0])) <= polk, "A shrinker is outside Polk"

    # Reconciliation: the independent count agrees with the spec's all-county 1,904 (AC-10) ...
    assert int(read_sql(engine, ELIGIBLE_STORES, {**Q3, "county": None}).iloc[0, 0]) == 1904
    # ... and the "Stores ranked" tile equals the same count for Polk.
    ranked = int(read_sql(engine, ELIGIBLE_STORES, {**Q3, "county": "POLK"}).iloc[0, 0])
    assert 0 < ranked < 1904
    _tile(screen4_polk, f"{ranked:,}")


def test_ac3_top10_share_tile_in_county_reconciles(engine, screen1_polk):
    # The share tile and its prior-year comparison both use the chosen county (spec: same county).
    this_year = read_sql(engine, COUNTY_TOP10_SHARE, {**LATEST, "county": "POLK"}).iloc[0, 0]
    prior = read_sql(
        engine, COUNTY_TOP10_SHARE,
        {"start": "2024-10-01", "next": LATEST["start"], "county": "POLK"},
    ).iloc[0, 0]
    tile = next((m for m in screen1_polk.metric if m.label == "Top 10 share of revenue"), None)
    assert tile is not None, f"No share tile; tiles: {[m.label for m in screen1_polk.metric]}"
    assert tile.value == f"{float(this_year):.1%}"
    assert f"{float(prior):.1%} prior year" in str(tile.delta)
