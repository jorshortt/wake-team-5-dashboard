"""Issue #19: Screen 1, Best buyers, as Justin sees it on load.

These tests open the app the way a viewer does (default settings: Latest
year, all counties) and read the two ranked bar charts and the headline
tiles off the page. Each figure is checked twice: against the value the
spec's acceptance criterion states, and against an independent SQL answer
written here that reaches it a different way (straight from the sales
table, without the county join or the code in dashboard/metrics.py).
"""

import base64
import json
from pathlib import Path

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

from dashboard.metrics import read_sql

from conftest import scalar

APP = Path(__file__).resolve().parent.parent / "streamlit_app.py"

# Latest year, written as a half-open range so the check does not share the
# app's BETWEEN dates.
LATEST = {"start": "2025-10-01", "next": "2026-10-01"}

INDEPENDENT_TOP10 = """
    SELECT st.store_name, SUM(s.{measure}) AS total
    FROM sales s
    JOIN store st ON st.store_no = s.store_no
    WHERE s.ordered_on >= CAST(:start AS date) AND s.ordered_on < CAST(:next AS date)
    GROUP BY s.store_no, st.store_name
    ORDER BY total DESC
    LIMIT 10
"""


@pytest.fixture(scope="module")
def screen1(engine):
    """Screen 1 as it first loads, with its default filters."""
    app = AppTest.from_file(str(APP), default_timeout=120).run()
    assert not app.exception, f"The app raised an error on load: {app.exception}"
    # The app opens on the cover, so go to Screen 1 by its web address.
    app._page_hash = next(h for h, info in app._registered_pages.items()
                          if info.get("url_pathname") == "best-buyers")
    app.run()
    assert not app.exception, f"Screen 1 raised an error on load: {app.exception}"
    return app


def _plain(values):
    """Chart values as a list; Plotly 6+ packs number arrays as base64 binary."""
    if isinstance(values, dict) and "bdata" in values:
        return np.frombuffer(base64.b64decode(values["bdata"]), dtype=values["dtype"]).tolist()
    return values


def _bar_charts(app):
    """Each bar chart on the page as (labels, values), largest first, in page order."""
    charts = []
    for element in app.get("plotly_chart"):
        figure = json.loads(element.proto.spec)
        bars = [t for t in figure.get("data", []) if t.get("type") == "bar"]
        if bars:
            pairs = sorted(zip(_plain(bars[0]["y"]), _plain(bars[0]["x"])), key=lambda p: p[1], reverse=True)
            charts.append(([p[0] for p in pairs], [p[1] for p in pairs]))
    return charts


def _independent_top10(engine, measure):
    return read_sql(engine, INDEPENDENT_TOP10.format(measure=measure), LATEST)


def _tile(app, value):
    """The headline tile showing this value, or a failure naming what is shown."""
    for metric in app.metric:
        if metric.value == value:
            return metric
    shown = [(m.label, m.value) for m in app.metric]
    pytest.fail(f"No tile shows {value}; tiles on screen: {shown}")


def test_ac1_screen(engine, screen1):
    charts = _bar_charts(screen1)
    assert charts, "Screen 1 shows no ranked bar chart"
    labels, values = charts[0]  # the first chart is revenue (design.md, Screen 1)

    # AC-1: the three best buyers by revenue, in order, at the spec's values.
    assert [v.upper() for v in labels[:3]] == [
        "HY-VEE #3 / BDI / DES MOINES",
        "CENTRAL CITY 2",
        "ANOTHER ROUND / DEWITT",
    ]
    assert [round(float(v), 2) for v in values[:3]] == [13435462.77, 12993439.99, 6319475.04]

    # Reconciliation: all ten bars equal an independent top 10 from the sales table.
    independent = _independent_top10(engine, "sale_dollars")
    assert len(labels) == 10
    assert [v.upper() for v in labels] == list(independent["store_name"])
    assert [round(float(v), 2) for v in values] == [round(float(v), 2) for v in independent["total"]]


def test_ac2_screen(engine, screen1):
    charts = _bar_charts(screen1)
    assert len(charts) >= 2, "Screen 1 needs a second ranked bar chart, by units"
    labels, values = charts[1]  # the second chart is units (design.md, Screen 1)

    # AC-2: the three best buyers by bottles, in order, at the spec's values.
    assert [v.upper() for v in labels[:3]] == [
        "HY-VEE #3 / BDI / DES MOINES",
        "CENTRAL CITY 2",
        "HY-VEE WINE AND SPIRITS #1 (1281) / IOWA CITY",
    ]
    assert [int(v) for v in values[:3]] == [695287, 656620, 388164]

    # Reconciliation: all ten bars equal an independent top 10 from the sales table.
    independent = _independent_top10(engine, "bottles_sold")
    assert len(labels) == 10
    assert [v.upper() for v in labels] == list(independent["store_name"])
    assert [int(v) for v in values] == [int(v) for v in independent["total"]]


def test_ac14_screen(engine, screen1):
    # Independent answers, straight from the sales table.
    rev = _independent_top10(engine, "sale_dollars")
    units = _independent_top10(engine, "bottles_sold")
    total = float(scalar(
        engine,
        "SELECT SUM(sale_dollars) FROM sales "
        "WHERE ordered_on >= CAST(:start AS date) AND ordered_on < CAST(:next AS date)",
        LATEST,
    ))
    stores = int(scalar(
        engine,
        "SELECT COUNT(DISTINCT store_no) FROM sales "
        "WHERE ordered_on >= CAST(:start AS date) AND ordered_on < CAST(:next AS date)",
        LATEST,
    ))
    prior_top10 = float(scalar(
        engine,
        "SELECT SUM(total) FROM (SELECT SUM(sale_dollars) AS total FROM sales "
        "WHERE ordered_on >= '2024-10-01' AND ordered_on < '2025-10-01' "
        "GROUP BY store_no ORDER BY total DESC LIMIT 10) t",
    ))
    prior_total = float(scalar(
        engine,
        "SELECT SUM(sale_dollars) FROM sales "
        "WHERE ordered_on >= '2024-10-01' AND ordered_on < '2025-10-01'",
    ))

    # The independent answers agree with AC-14 before we judge the screen.
    top10_rev = float(rev["total"].sum())
    assert round(top10_rev, 2) == 60841399.59
    assert round(total, 2) == 417853316.54
    assert stores == 2260
    assert round(prior_top10, 2) == 62889493.05
    assert round(prior_total, 2) == 432419289.55

    # Tile: top store's revenue, against the top-10 average ($6,084,139.96).
    top_store = _tile(screen1, "$13,435,463")
    gap = float(rev["total"].iloc[0]) - top10_rev / 10
    assert top_store.delta.startswith(f"+${gap:,.0f}")  # +$7,351,323

    # Tile: top 10's share of revenue, against the prior year's own top 10.
    share, prior_share = top10_rev / total, prior_top10 / prior_total
    assert f"{share:.1%}" == "14.6%" and f"{prior_share:.1%}" == "14.5%"
    share_tile = _tile(screen1, "14.6%")
    assert share_tile.delta, "The share tile needs its prior-year comparison"
    assert share_tile.delta.startswith("+")  # the share rose from 14.5%

    # Tile: stores with sales in the selection.
    _tile(screen1, "2,260")

    # Tile: top store's units, against the top-10 average (329,877 bottles).
    top_units = _tile(screen1, "695,287")
    avg_units = float(units["total"].mean())
    assert f"{avg_units:,.0f}" == "329,877"
    assert top_units.delta.startswith(f"+{695287 - avg_units:,.0f}")
