"""The cover page (Issue #29): the app opens on the database's name and the brief, word for word."""

from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from dashboard.metrics import read_sql

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def cover(engine):
    app = AppTest.from_file(str(ROOT / "streamlit_app.py"), default_timeout=120).run()
    assert not app.exception, f"The app raised an error on load: {app.exception}"
    yield app
    st.cache_data.clear()  # later tests check what the app does with nothing cached


def _text(app):
    return "\n".join(e.value for kind in ("title", "caption", "markdown") for e in getattr(app, kind))


def test_cover_names_the_database_and_shows_the_brief(cover):
    assert "prairie_spirits" in _text(cover)
    brief = (ROOT / "briefs" / "stakeholder-email.md").read_text(encoding="utf-8")
    assert brief.split("\n", 1)[1].strip() in [m.value for m in cover.markdown]
    assert not cover.radio and not cover.selectbox, "The cover has no filters"


def test_cover_numbers_reconcile(engine, cover):
    stores = read_sql(engine, """
        SELECT store_no, SUM(sale_dollars) AS revenue FROM sales
        WHERE ordered_on BETWEEN DATE '2025-10-01' AND DATE '2026-09-30'
        GROUP BY store_no ORDER BY revenue DESC
    """)
    revenue = stores["revenue"].astype(float)
    assert f"Ten stores bring in {revenue.head(10).sum() / revenue.sum():.1%} of our revenue" in _text(cover)
    assert f"Out of {len(stores):,} Iowa stores" in _text(cover)
