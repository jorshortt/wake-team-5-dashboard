"""Issue #40: Screen 1 shows "Stores in selection" out of all stores (AC-14).

"All stores" means the stores in the selected county, or all of Iowa when no
county is picked. Each figure is checked against SQL written here.
"""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from dashboard import metrics

from conftest import scalar

APP = Path(__file__).resolve().parent.parent / "streamlit_app.py"

ALL_STORES = """
    SELECT COUNT(*) FROM store
    WHERE CAST(:county AS text) IS NULL
       OR county_fips IN (SELECT county_fips FROM county WHERE county_name = :county)
"""


@pytest.mark.parametrize("period", ["Latest year", "All available data"])
@pytest.mark.parametrize("county", [None, "POLK"])
def test_all_stores_reconciles(engine, period, county):
    tiles = metrics.store_tiles(engine, period, county).iloc[0]
    assert int(tiles["all_stores"]) == scalar(engine, ALL_STORES, {"county": county})


def _tile(app):
    return next(m for m in app.metric if m.label == "Stores in selection")


def test_ac14_tile_shows_all_iowa_then_the_picked_county(engine):
    app = AppTest.from_file(str(APP), default_timeout=120).run()
    # The app opens on the cover, so go to Screen 1 by its web address.
    app._page_hash = next(h for h, info in app._registered_pages.items()
                          if info.get("url_pathname") == "best-buyers")
    app.run()
    assert not app.exception
    assert _tile(app).value == "2,260"
    assert _tile(app).delta == "of 2,613 stores in Iowa"

    next(s for s in app.selectbox if s.label == "County").select("Polk").run()
    assert not app.exception
    polk = scalar(engine, ALL_STORES, {"county": "POLK"})
    assert _tile(app).delta == f"of {polk:,} stores in Polk County"
