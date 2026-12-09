"""Issue #26: the quarter picker on Screen 4 (Growth and shrinkage).

AC-11: with Latest year, the picker lists Q4 2025, Q1 2026, Q2 2026 and Q3 2026,
and Q4 2025 is compared with Q3 2025. The spec also says "All available data"
lists every complete quarter since Q1 2023, and the picker opens on the most
recent complete quarter (Q3 2026).

The tests open the app the way a viewer does and find the picker in the sidebar
by its label (any sidebar choice box with "quarter" in its label). The figures
for Q4 2025 are checked against independent SQL written here straight from the
sales table, with half-open date ranges, so it does not share the app's BETWEEN dates.
"""

import re
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from dashboard.metrics import PERIODS, read_sql

from test_filter_period import _choose, _open
from test_screen_best_buyers import _bar_charts, _tile

APP = Path(__file__).resolve().parent.parent / "streamlit_app.py"

LATEST_YEAR_QUARTERS = ["Q4 2025", "Q1 2026", "Q2 2026", "Q3 2026"]
# Q4 2025 and the quarter before it (Q3 2025), as half-open date ranges.
Q4_2025 = {"prev": "2025-07-01", "start": "2025-10-01", "next": "2026-01-01"}

# Per store: revenue in the quarter before and in the chosen quarter (net of returns).
# Ranked stores had at least $5,000 before and at least one sale in the chosen quarter.
RANKED = """
    SELECT s.store_no, st.store_name,
           SUM(CASE WHEN s.ordered_on >= CAST(:prev AS date) AND s.ordered_on < CAST(:start AS date)
                    THEN s.sale_dollars ELSE 0 END) AS before,
           SUM(CASE WHEN s.ordered_on >= CAST(:start AS date) AND s.ordered_on < CAST(:next AS date)
                    THEN s.sale_dollars ELSE 0 END) AS during
    FROM sales s JOIN store st ON st.store_no = s.store_no
    WHERE s.ordered_on >= CAST(:prev AS date) AND s.ordered_on < CAST(:next AS date)
    GROUP BY s.store_no, st.store_name
    HAVING SUM(CASE WHEN s.ordered_on >= CAST(:prev AS date) AND s.ordered_on < CAST(:start AS date)
                    THEN s.sale_dollars ELSE 0 END) >= 5000
       AND COUNT(*) FILTER (WHERE s.ordered_on >= CAST(:start AS date)
                              AND s.ordered_on < CAST(:next AS date)) > 0
"""
RANKED_COUNT = f"SELECT COUNT(*) FROM ({RANKED}) r"
TOP_GROWER = f"SELECT store_name FROM ({RANKED}) r ORDER BY (during - before) / before DESC LIMIT 1"
TOP_SHRINKER = f"SELECT store_name FROM ({RANKED}) r ORDER BY (during - before) / before ASC LIMIT 1"


def _quarter_picker(app):
    """The sidebar's quarter picker, or a failure naming the filters the sidebar does have."""
    for widget in app.sidebar.selectbox:
        if "quarter" in (widget.label or "").lower():
            return widget
    shown = [w.label for w in list(app.sidebar.radio) + list(app.sidebar.selectbox)]
    pytest.fail(f"No quarter picker in the sidebar; sidebar filters: {shown}")


def _growth_screen(period=None):
    app = AppTest.from_file(str(APP), default_timeout=120).run()
    assert not app.exception, f"The app raised an error on load: {app.exception}"
    _open(app, "growth")
    if period:
        _choose(app, period)
    return app


def _store_name(label):
    return re.sub(r" \(store \d+\)$", "", label).upper()


@pytest.fixture(scope="module")
def latest_year():
    return _growth_screen()


@pytest.fixture(scope="module")
def q4_2025():
    app = _growth_screen()
    _quarter_picker(app).select("Q4 2025").run()
    assert not app.exception, f"Picking Q4 2025 raised an error: {app.exception}"
    return app


def test_ac11_picker_latest_year(latest_year):
    assert list(_quarter_picker(latest_year).options) == LATEST_YEAR_QUARTERS


def test_ac11_picker_opens_on_latest_complete_quarter(latest_year):
    assert _quarter_picker(latest_year).value == "Q3 2026"


def test_all_available_data_lists_every_complete_quarter_since_q1_2023():
    app = _growth_screen(PERIODS[-1])
    options = list(_quarter_picker(app).options)
    assert options[0] == "Q1 2023" and options[-1] == "Q3 2026"
    assert len(options) == 15, f"Expected 15 complete quarters, the picker lists {len(options)}"
    assert "Q4 2026" not in options  # October 2026 is a partial quarter
    assert _quarter_picker(app).value == "Q3 2026"


def test_ac11_q4_2025_is_compared_with_q3_2025(q4_2025):
    # The screen's own captions say which two quarters are being compared.
    text = " ".join(s.value for s in q4_2025.subheader) + " " + " ".join(c.value for c in q4_2025.caption)
    assert "Q4 2025" in text and "Q3 2025" in text, f"Captions do not name Q4 2025 vs Q3 2025: {text!r}"


def test_ac11_q4_2025_stores_ranked_reconciles(engine, q4_2025):
    ranked = int(read_sql(engine, RANKED_COUNT, Q4_2025).iloc[0, 0])
    assert ranked > 0
    _tile(q4_2025, f"{ranked:,}")


def test_ac11_q4_2025_top_grower_and_shrinker_reconcile(engine, q4_2025):
    growers, shrinkers = _bar_charts(q4_2025)[:2]
    # Bars are sorted by size of change: the first label of each chart is the top store.
    assert _store_name(growers[0][0]) == read_sql(engine, TOP_GROWER, Q4_2025).iloc[0, 0]
    # Shrinkers are negative, so the helper's largest-first order puts the biggest shrinker last.
    assert _store_name(shrinkers[0][-1]) == read_sql(engine, TOP_SHRINKER, Q4_2025).iloc[0, 0]


def test_first_quarter_has_nothing_to_compare_and_does_not_crash():
    # Q1 2023 is the first quarter of the data: no quarter before it, so no store is ranked.
    app = _growth_screen(PERIODS[-1])
    _quarter_picker(app).select("Q1 2023").run()
    assert not app.exception, f"Picking Q1 2023 raised an error: {app.exception}"
    notes = [i.value for i in app.info]
    assert any("Q1 2023" in n and n.startswith("No data for") for n in notes), f"No 'nothing to show' note: {notes}"
