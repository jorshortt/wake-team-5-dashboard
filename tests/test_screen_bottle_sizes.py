"""Issue #21: Screen 3, Bottle sizes, as Justin sees it.

These tests open the app on the Bottle sizes page (default settings: Latest
year, Polk) and read the ranked bar chart and the headline tiles off the
page. Each figure is checked twice: against the value the spec's acceptance
criterion states, and against an independent SQL answer written here that
reaches it a different way (it finds Polk's stores through the store table's
county code, and counts straight from the sales table).
"""

import base64
import json
from pathlib import Path

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

from dashboard.metrics import read_sql

APP = Path(__file__).resolve().parent.parent / "streamlit_app.py"

# Latest year, written as half-open ranges so the check does not share the
# app's BETWEEN dates.
LATEST = {"start": "2025-10-01", "next": "2026-10-01"}
PRIOR = {"start": "2024-10-01", "next": "2025-10-01"}

INDEPENDENT_SIZES = """
    SELECT s.bottle_volume_ml AS size_ml, SUM(s.bottles_sold) AS units
    FROM sales s
    WHERE s.ordered_on >= CAST(:start AS date) AND s.ordered_on < CAST(:next AS date)
      AND s.store_no IN (
          SELECT st.store_no FROM store st
          WHERE st.county_fips = (SELECT county_fips FROM county WHERE county_name = 'POLK'))
    GROUP BY s.bottle_volume_ml
    ORDER BY units DESC, size_ml
"""


@pytest.fixture(scope="module")
def screen3(engine):
    """The app on Screen 3 with its default filters."""
    app = AppTest.from_file(str(APP), default_timeout=120).run()
    assert not app.exception, f"The app raised an error on load: {app.exception}"
    # The menu's pages are functions, not files, so find Screen 3 by its web address.
    page = next(
        (h for h, info in app._registered_pages.items() if info.get("url_pathname") == "bottle-sizes"),
        None,
    )
    assert page, "The page menu has no Bottle sizes page at /bottle-sizes"
    app._page_hash = page
    app.run()
    assert not app.exception, f"Screen 3 raised an error on load: {app.exception}"
    return app


def _plain(values):
    """Chart values as a list; Plotly 6+ packs number arrays as base64 binary."""
    if isinstance(values, dict) and "bdata" in values:
        return np.frombuffer(base64.b64decode(values["bdata"]), dtype=values["dtype"]).tolist()
    return values


def _bars(app):
    """The first bar chart on the page as (labels, values), largest first."""
    for element in app.get("plotly_chart"):
        figure = json.loads(element.proto.spec)
        bars = [t for t in figure.get("data", []) if t.get("type") == "bar"]
        if bars:
            pairs = sorted(zip(_plain(bars[0]["y"]), _plain(bars[0]["x"])), key=lambda p: p[1], reverse=True)
            return [p[0] for p in pairs], [p[1] for p in pairs]
    pytest.fail("Screen 3 shows no ranked bar chart")


def _tile(app, value):
    """The headline tile showing this value, or a failure naming what is shown."""
    for metric in app.metric:
        if metric.value == value:
            return metric
    shown = [(m.label, m.value) for m in app.metric]
    pytest.fail(f"No tile shows {value}; tiles on screen: {shown}")


def _sizes(engine, window):
    return read_sql(engine, INDEPENDENT_SIZES, window)


def test_ac8_screen(engine, screen3):
    labels, values = _bars(screen3)

    # AC-8: 750 mL leads at 2,153,874 units, then 1000 mL, then 100 mL.
    assert labels[:3] == ["750 mL", "1000 mL", "100 mL"]
    assert [int(v) for v in values[:3]] == [2153874, 1049799, 985258]

    # Reconciliation: every bar equals an independent count from the sales table.
    independent = _sizes(engine, LATEST).head(len(labels))
    assert len(labels) == 10
    assert dict(zip(labels, (int(v) for v in values))) == {
        f"{size:g} mL": int(units) for size, units in zip(independent["size_ml"], independent["units"])
    }

    # The takeaway names the top size and the county.
    assert any("750 mL" in s.value and "Polk" in s.value for s in screen3.subheader), (
        f"No takeaway names 750 mL and Polk; headlines: {[s.value for s in screen3.subheader]}"
    )


def test_ac18_screen(engine, screen3):
    # Independent answers, straight from the sales table.
    sizes, prior = _sizes(engine, LATEST), _sizes(engine, PRIOR)
    top, second = int(sizes["units"].iloc[0]), int(sizes["units"].iloc[1])
    county, prior_county = int(sizes["units"].sum()), int(prior["units"].sum())
    prior_top = int(prior.loc[prior["size_ml"] == sizes["size_ml"].iloc[0], "units"].iloc[0])

    # The independent answers agree with AC-18 before we judge the screen.
    assert (top, second, top - second) == (2153874, 1049799, 1104075)
    assert (county, prior_county, prior_top) == (6787564, 6896813, 2174023)
    assert f"{top / county:.1%}" == "31.7%" and f"{prior_top / prior_county:.1%}" == "31.5%"

    # Tile: the top size's units, with its lead over 2nd place.
    top_tile = _tile(screen3, "2,153,874")
    assert top_tile.delta.startswith("+1,104,075")
    assert "2nd place" in top_tile.delta

    # Tile: the top size's share of Polk's units, against the prior year's 31.5%.
    share_tile = _tile(screen3, "31.7%")
    assert share_tile.delta.startswith("+")  # the share rose from 31.5%
    assert "31.5%" in share_tile.delta and "prior year" in share_tile.delta

    # Tile: the lead over 2nd place.
    lead_tile = _tile(screen3, "1,104,075")
    assert "2nd place" in (lead_tile.label + (lead_tile.delta or ""))
