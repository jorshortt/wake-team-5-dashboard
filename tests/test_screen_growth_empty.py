"""Issue #22, review finding: Screen 4 with no eligible stores shows a short note.

The first quarter of the data (Q1 2023 in "All available data") has no
quarter before it, so no store qualifies for ranking. design.md ("When there
is nothing to show") asks for charts.nothing_to_show in place of empty charts.
The quarter picker arrives in Phase 4, so this test feeds the screen an empty
answer in place of the database's.
"""

from pathlib import Path

import pandas as pd
import streamlit as st
from streamlit.testing.v1 import AppTest

from dashboard import metrics

APP = Path(__file__).resolve().parent.parent / "streamlit_app.py"
COLUMNS = ["store_no", "store_name", "county_name", "revenue", "previous_revenue",
           "dollar_change", "pct_change", "prior_quarter_pct_change"]


def _no_eligible_stores(engine, period, quarter, county=None):
    empty = pd.DataFrame(columns=COLUMNS)
    return {"growers": empty, "shrinkers": empty.copy(),
            "eligible_stores": 0, "net_dollar_change": 0.0}


def test_screen_4_with_no_eligible_stores_shows_a_note(monkeypatch):
    monkeypatch.setattr(metrics, "quarterly_change", _no_eligible_stores)
    st.cache_data.clear()  # so the screen asks again instead of reusing a cached answer
    try:
        app = AppTest.from_file(str(APP), default_timeout=120).run()
        page = next(h for h, info in app._registered_pages.items()
                    if info.get("url_pathname") == "growth")
        app._page_hash = page
        app.run()
    finally:
        st.cache_data.clear()  # leave no fake answer behind for other tests

    assert not app.exception, f"Screen 4 raised an error: {app.exception}"
    notes = [str(n.value) for n in app.info]
    assert any(n.startswith("No data for") for n in notes), f"No 'nothing to show' note; notes: {notes}"
    assert not app.get("plotly_chart"), "Screen 4 drew a chart with no eligible stores"
    assert not app.metric, "Screen 4 showed tiles with no eligible stores"
    assert not app.dataframe, "Screen 4 showed a table with no eligible stores"
