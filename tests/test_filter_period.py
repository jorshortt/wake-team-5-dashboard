"""Issue #23: the Time period toggle, on every screen (AC-12).

These tests open the app the way a viewer does, find the "Time period" filter
in the sidebar (design.md puts it there on every screen), switch it, and read
the charts off the page. Each figure is checked against an independent SQL
answer written here straight from the sales table, with its own half-open
date range (>= first day, < the day after the last day), so the check does
not share the app's BETWEEN dates.

The rule under test: "Latest year" counts sales from 2025-10-01 to 2026-09-30;
"All available data" counts 2023-01-02 to 2026-09-30; October 2026 is never
counted by either.
"""

import base64
import json
from pathlib import Path

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

from conftest import scalar
from dashboard.metrics import read_sql

APP = Path(__file__).resolve().parent.parent / "streamlit_app.py"

LATEST = {"start": "2025-10-01", "next": "2026-10-01"}
ALL_DATA = {"start": "2023-01-02", "next": "2026-10-01"}

LATEST_YEAR_CHOICE = "Latest year"
ALL_DATA_CHOICE = "All available data"

TOP10_STORES = """
    SELECT st.store_name, SUM(s.sale_dollars) AS total
    FROM sales s
    JOIN store st ON st.store_no = s.store_no
    WHERE s.ordered_on >= CAST(:start AS date) AND s.ordered_on < CAST(:next AS date)
    GROUP BY s.store_no, st.store_name
    ORDER BY total DESC
    LIMIT 10
"""

TOP5_POLK_VENDORS = """
    SELECT s.vendor_number, SUM(s.sale_dollars) AS rev
    FROM sales s
    JOIN store st ON st.store_no = s.store_no
    JOIN county c ON c.county_fips = st.county_fips
    WHERE c.county_name = 'POLK'
      AND s.ordered_on >= CAST(:start AS date) AND s.ordered_on < CAST(:next AS date)
    GROUP BY s.vendor_number
    ORDER BY rev DESC
    LIMIT 5
"""

POLK_SIZES = """
    SELECT s.bottle_volume_ml AS size_ml, SUM(s.bottles_sold) AS units
    FROM sales s
    JOIN store st ON st.store_no = s.store_no
    JOIN county c ON c.county_fips = st.county_fips
    WHERE c.county_name = 'POLK'
      AND s.ordered_on >= CAST(:start AS date) AND s.ordered_on < CAST(:next AS date)
    GROUP BY s.bottle_volume_ml
    ORDER BY units DESC
    LIMIT 10
"""

SCREENS = {
    "best-buyers": "Screen 1",
    "vendors": "Screen 2",
    "bottle-sizes": "Screen 3",
    "growth": "Screen 4",
}


# ---------------------------------------------------------------------------
# Helpers: open a screen, find the filter, read what is drawn
# ---------------------------------------------------------------------------


@pytest.fixture
def app(engine):
    """A fresh app on its first screen with every filter at its default."""
    started = AppTest.from_file(str(APP), default_timeout=120).run()
    assert not started.exception, f"The app raised an error on load: {started.exception}"
    return started


def _open(app, url_path):
    """Go to a screen by its web address (the menu's pages are functions, not files)."""
    # The default page (Screen 1) is registered under an empty web address.
    wanted = "" if url_path == "best-buyers" else url_path
    page = next(
        (h for h, info in app._registered_pages.items() if info.get("url_pathname") == wanted),
        None,
    )
    assert page, f"The page menu has no page at /{url_path}"
    app._page_hash = page
    app.run()
    assert not app.exception, f"/{url_path} raised an error: {app.exception}"


def _period_filter(app):
    """The sidebar's "Time period" filter, whichever kind of choice box it is."""
    for widgets in (app.sidebar.radio, app.sidebar.selectbox):
        for widget in widgets:
            if "time period" in (widget.label or "").lower():
                return widget
    shown = [w.label for w in list(app.sidebar.radio) + list(app.sidebar.selectbox)]
    pytest.fail(f'No "Time period" filter in the sidebar; sidebar filters: {shown}')


def _choose(app, choice):
    _period_filter(app).set_value(choice).run()
    assert not app.exception, f"Choosing {choice!r} raised an error: {app.exception}"


def _plain(values):
    """Chart values as a list; Plotly 6+ packs number arrays as base64 binary."""
    if isinstance(values, dict) and "bdata" in values:
        return np.frombuffer(base64.b64decode(values["bdata"]), dtype=values["dtype"]).tolist()
    return values


def _first_bars(app):
    """The first bar chart on the page as (labels, values), largest value first."""
    for element in app.get("plotly_chart"):
        figure = json.loads(element.proto.spec)
        bars = [t for t in figure.get("data", []) if t.get("type") == "bar"]
        if bars:
            pairs = sorted(zip(_plain(bars[0]["y"]), _plain(bars[0]["x"])), key=lambda p: p[1], reverse=True)
            return [p[0] for p in pairs], [p[1] for p in pairs]
    pytest.fail("The screen shows no ranked bar chart")


def _page_text(app) -> str:
    parts = [m.value for m in app.markdown] + [m.value for m in app.metric]
    parts += [m.label for m in app.metric] + [c.value for c in app.caption]
    return " ".join(str(p) for p in parts)


def _rounded(values, places=2):
    return [round(float(v), places) for v in values]


# ---------------------------------------------------------------------------
# What the toggle does on each screen
# ---------------------------------------------------------------------------


def _screen_1_matches(engine, app, window):
    labels, values = _first_bars(app)  # the first chart is revenue (design.md, Screen 1)
    expected = read_sql(engine, TOP10_STORES, window)
    assert labels == list(expected["store_name"])
    assert _rounded(values) == _rounded(expected["total"])


def _screen_2_matches(engine, app, window):
    _, values = _first_bars(app)  # the first chart is Polk's top 5 vendors (design.md, Screen 2)
    expected = read_sql(engine, TOP5_POLK_VENDORS, window)
    assert _rounded(values) == _rounded(expected["rev"])


def _screen_3_matches(engine, app, window):
    labels, values = _first_bars(app)  # the first chart is Polk's units by bottle size
    expected = read_sql(engine, POLK_SIZES, window)
    assert dict(zip(labels, (int(v) for v in values))) == {
        f"{size:g} mL": int(units) for size, units in zip(expected["size_ml"], expected["units"])
    }


@pytest.mark.parametrize("url_path", ["best-buyers", "vendors", "bottle-sizes", "growth"])
def test_ac12_toggle_offered_on_every_screen(app, url_path):
    # Given any screen, the sidebar offers the two periods, and Latest year is the default.
    _open(app, url_path)
    toggle = _period_filter(app)
    assert list(toggle.options) == [LATEST_YEAR_CHOICE, ALL_DATA_CHOICE], SCREENS[url_path]
    assert toggle.value == LATEST_YEAR_CHOICE, f"{SCREENS[url_path]} does not default to Latest year"


def test_ac12_toggle_all_screens(engine, app):
    # The data really holds October 2026 and starts on 2023-01-02, so the dates below mean something.
    assert scalar(engine, "SELECT MIN(ordered_on) FROM sales").isoformat() == "2023-01-02"
    assert scalar(engine, "SELECT COUNT(*) FROM sales WHERE ordered_on >= DATE '2026-10-01'") > 0

    checks = {
        "best-buyers": _screen_1_matches,
        "vendors": _screen_2_matches,
        "bottle-sizes": _screen_3_matches,
    }

    # Given Latest year (the default), when each screen loads, no sale outside
    # 2025-10-01 to 2026-09-30 is counted: every bar equals the independent answer.
    for url_path, matches in checks.items():
        _open(app, url_path)
        matches(engine, app, LATEST)

    # Given All available data, sales from 2023-01-02 onward are included and
    # October 2026 is still excluded: every bar equals the independent answer
    # over 2023-01-02 to 2026-09-30.
    _choose(app, ALL_DATA_CHOICE)
    for url_path, matches in checks.items():
        _open(app, url_path)
        assert _period_filter(app).value == ALL_DATA_CHOICE, (
            f"{SCREENS[url_path]} did not keep the All available data choice"
        )
        matches(engine, app, ALL_DATA)

    # Screen 4 shows the latest complete quarter in both periods: Q3 2026, never a quarter in October 2026.
    _open(app, "growth")
    text = _page_text(app)
    assert "Q3 2026" in text, "Screen 4 does not name Q3 2026 under All available data"
    assert "Q4 2026" not in text, "Screen 4 reaches into October 2026 under All available data"


def test_ac12_back_to_latest_year_restores_the_figures(engine, app):
    # Switching to All available data and back leaves Screen 1 exactly as it first loaded (AC-1).
    _open(app, "best-buyers")
    _choose(app, ALL_DATA_CHOICE)
    _choose(app, LATEST_YEAR_CHOICE)
    labels, values = _first_bars(app)
    assert labels[:3] == ["HY-VEE #3 / BDI / DES MOINES", "CENTRAL CITY 2", "ANOTHER ROUND / DEWITT"]
    assert _rounded(values[:3]) == [13435462.77, 12993439.99, 6319475.04]
