"""Issue #25: the county picker (Screens 2 and 3) and the vendor and category pickers (Screen 2).

AC-7: with no county selected, Screen 2 shows no vendor list and asks for a
county; there is no "all counties" option.
AC-17: Latest year, Polk and DIAGEO AMERICAS: the category dropdown defaults
to CANADIAN WHISKIES.
Also from the spec: Screen 2 opens on Polk and its top vendor; Screen 3 opens
on Polk and has a county picker only (no vendor picker).

The screen tests open the app the way a viewer does and find each picker in
the sidebar by its label ("County", "Vendor", "Category"). The list tests
check the choices the pickers offer against independent SQL written here
straight from the sales table, with half-open date ranges (>= first day,
< the day after the last), so they do not share the app's BETWEEN dates.
"""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from dashboard import metrics
from dashboard.metrics import read_sql

from test_filter_period import _first_bars, _open
from test_screen_vendors import _page_text

APP = Path(__file__).resolve().parent.parent / "streamlit_app.py"

LATEST = {"start": "2025-10-01", "next": "2026-10-01"}
LATEST_YEAR = "Latest year"

IN_RANGE = "s.ordered_on >= CAST(:start AS date) AND s.ordered_on < CAST(:next AS date)"
IN_COUNTY = (
    "s.store_no IN (SELECT store_no FROM store WHERE county_fips = "
    "(SELECT county_fips FROM county WHERE county_name = :county))"
)

# Counties that have at least one sale, straight from the sales table.
COUNTIES_WITH_SALES = """
    SELECT DISTINCT (SELECT county_name FROM county c WHERE c.county_fips = st.county_fips) AS county_name
    FROM store st
    WHERE st.store_no IN (SELECT store_no FROM sales)
"""

# Every vendor's revenue in one county, highest first.
COUNTY_VENDORS = f"""
    SELECT s.vendor_number,
           (SELECT vendor_name FROM vendor v WHERE v.vendor_number = s.vendor_number) AS vendor_name,
           SUM(s.sale_dollars) AS revenue
    FROM sales s
    WHERE {IN_RANGE} AND {IN_COUNTY}
    GROUP BY s.vendor_number
    ORDER BY revenue DESC
"""

# One vendor's revenue per category in one county, highest first.
VENDOR_CATEGORIES = f"""
    SELECT (SELECT category_name FROM category k WHERE k.category_code = s.category_code) AS category_name,
           SUM(s.sale_dollars) AS revenue
    FROM sales s
    WHERE {IN_RANGE} AND {IN_COUNTY} AND s.vendor_number = :vendor
    GROUP BY s.category_code
    ORDER BY revenue DESC
"""

# Units per bottle size in one county, highest first.
COUNTY_SIZES = f"""
    SELECT s.bottle_volume_ml AS size_ml, SUM(s.bottles_sold) AS units
    FROM sales s
    WHERE {IN_RANGE} AND {IN_COUNTY}
    GROUP BY s.bottle_volume_ml
    ORDER BY units DESC
"""


def _words(value) -> str:
    """A name in capitals with its spacing tidied, so "Polk" and "POLK" compare equal."""
    return " ".join(str(value).upper().split())


def _params(county):
    return {**LATEST, "county": county}


def _county_vendors(engine, county):
    return read_sql(engine, COUNTY_VENDORS, _params(county))


def _vendor_categories(engine, county, vendor_number):
    return read_sql(engine, VENDOR_CATEGORIES, {**_params(county), "vendor": str(vendor_number)})


def _picker(app, label):
    """The sidebar choice box with this label, or None when the screen has none."""
    for widget in app.sidebar.selectbox:
        if label.lower() in (widget.label or "").lower():
            return widget
    return None


def _need_picker(app, label):
    found = _picker(app, label)
    if found is None:
        shown = [w.label for w in app.sidebar.selectbox]
        pytest.fail(f'No "{label}" picker in the sidebar; sidebar pickers: {shown}')
    return found


def _is_all_option(option) -> bool:
    return _words(option) in ("ALL", "ALL COUNTIES", "(ALL)", "ALL COUNTY")


def _option(picker, name):
    """The picker's own spelling of a name ("Polk" or "POLK"), or a failure naming the options."""
    for option in picker.options:
        if _words(option) == _words(name):
            return option
    pytest.fail(f'"{name}" is not offered in the {picker.label} picker (first options: {picker.options[:5]})')


def _screen(engine, url_path):
    """A fresh app opened on one screen with default filters."""
    app = AppTest.from_file(str(APP), default_timeout=120).run()
    assert not app.exception, f"The app raised an error on load: {app.exception}"
    _open(app, url_path)
    return app


@pytest.fixture
def screen2(engine):
    return _screen(engine, "vendors")


@pytest.fixture
def screen3(engine):
    return _screen(engine, "bottle-sizes")


# --- The choices the pickers offer, reconciled to the sales table ----------

def test_ac7_county_choices_reconcile_to_counties_with_sales(engine):
    offered = metrics.county_choices(engine)["county_name"].tolist()
    independent = read_sql(engine, COUNTIES_WITH_SALES)["county_name"].tolist()
    assert offered == sorted(independent), "The picker should list each county that has sales, A to Z"
    assert len(offered) == 99


def test_ac7_county_choices_have_no_all_counties_option(engine):
    offered = metrics.county_choices(engine)["county_name"].tolist()
    assert not [name for name in offered if _is_all_option(name)]


def test_ac7_vendor_choices_reconcile_to_polk_sales(engine):
    offered = metrics.vendor_choices(engine, LATEST_YEAR, "POLK")
    independent = _county_vendors(engine, "POLK")
    assert len(offered) == len(independent) == 188
    assert str(offered.iloc[0]["vendor_number"]) == str(independent.iloc[0]["vendor_number"])
    assert _words(offered.iloc[0]["vendor_name"]) == "DIAGEO AMERICAS"
    assert round(float(offered["revenue"].sum()), 2) == round(float(independent["revenue"].sum()), 2)
    assert round(float(offered.iloc[0]["revenue"]), 2) == round(float(independent.iloc[0]["revenue"]), 2)


def test_ac17_category_choices_reconcile_to_diageo_in_polk(engine):
    diageo = _county_vendors(engine, "POLK").iloc[0]["vendor_number"]
    offered = metrics.category_choices(engine, LATEST_YEAR, "POLK", str(diageo))
    independent = _vendor_categories(engine, "POLK", diageo)
    assert len(offered) == len(independent)
    assert _words(offered.iloc[0]["category_name"]) == "CANADIAN WHISKIES"
    assert round(float(offered.iloc[0]["revenue"]), 2) == round(float(independent.iloc[0]["revenue"]), 2)
    assert round(float(offered["revenue"].sum()), 2) == round(float(independent["revenue"].sum()), 2)


# --- Screen 2 as the viewer sees it ----------------------------------------

def test_ac7_no_county_prompt(screen2):
    # Given Screen 2, when no county is selected...
    _need_picker(screen2, "County").set_value(None).run()
    assert not screen2.exception, f"Clearing the county raised an error: {screen2.exception}"
    # ...then no vendor list is shown (no charts, no tiles)...
    assert not screen2.get("plotly_chart"), "A chart is still shown with no county selected"
    assert not list(screen2.metric), "Headline tiles are still shown with no county selected"
    # ...and the page asks for a county.
    asked = [
        str(e.value) for kind in ("info", "warning", "markdown", "caption", "error")
        for e in getattr(screen2, kind)
    ]
    assert any(
        "county" in text.lower() and any(w in text.lower() for w in ("choose", "select", "pick"))
        for text in asked
    ), f"The page does not ask for a county; text shown: {asked}"


def test_ac7_screen2_county_picker_has_no_all_counties_option(screen2):
    county = _need_picker(screen2, "County")
    assert not [o for o in county.options if _is_all_option(o)]
    assert len(county.options) == 99


def test_screen2_defaults_to_polk_and_the_top_vendor(engine, screen2):
    assert _words(_need_picker(screen2, "County").value) == "POLK"
    top = _county_vendors(engine, "POLK").iloc[0]["vendor_name"]
    assert _words(_need_picker(screen2, "Vendor").value) == _words(top) == "DIAGEO AMERICAS"


def test_ac17_category_default(screen2):
    # Given Latest year, Polk and DIAGEO AMERICAS, the category dropdown defaults to CANADIAN WHISKIES.
    assert _words(_need_picker(screen2, "Vendor").value) == "DIAGEO AMERICAS"
    assert _words(_need_picker(screen2, "Category").value) == "CANADIAN WHISKIES"


def test_screen2_choosing_a_county_resets_vendor_and_category_to_its_defaults(engine, screen2):
    county = _need_picker(screen2, "County")
    county.set_value(_option(county, "STORY")).run()
    assert not screen2.exception, f"Choosing Story raised an error: {screen2.exception}"
    vendors = _county_vendors(engine, "STORY")
    top = vendors.iloc[0]
    top_category = _vendor_categories(engine, "STORY", top["vendor_number"]).iloc[0]["category_name"]
    assert _words(_need_picker(screen2, "Vendor").value) == _words(top["vendor_name"])
    assert _words(_need_picker(screen2, "Category").value) == _words(top_category)


# --- Screen 3: a county picker only -----------------------------------------

def test_screen3_has_a_county_picker_and_no_vendor_picker(screen3):
    county = _need_picker(screen3, "County")
    assert _words(county.value) == "POLK"
    assert not [o for o in county.options if _is_all_option(o)]
    assert _picker(screen3, "Vendor") is None, "Screen 3 should not offer a vendor picker"
    assert _picker(screen3, "Category") is None, "Screen 3 should not offer a category picker"


def test_screen3_choosing_a_county_shows_that_countys_sizes(engine, screen3):
    county = _need_picker(screen3, "County")
    county.set_value(_option(county, "STORY")).run()
    assert not screen3.exception, f"Choosing Story raised an error: {screen3.exception}"
    sizes = read_sql(engine, COUNTY_SIZES, _params("STORY"))
    labels, values = _first_bars(screen3)
    assert labels[0] == f"{float(sizes.iloc[0]['size_ml']):g} mL"
    assert round(float(values[0])) == round(float(sizes.iloc[0]["units"]))
    assert "Story" in _page_text(screen3)


# --- Added after review of PR #45: picks survive a trip to another screen ----

def test_screen2_picks_are_kept_when_leaving_and_returning(engine, screen2):
    county = _need_picker(screen2, "County")
    county.set_value(_option(county, "STORY")).run()
    vendors = _county_vendors(engine, "STORY")
    second = vendors.iloc[1]["vendor_name"]
    vendor = _need_picker(screen2, "Vendor")
    vendor.set_value(_option(vendor, second)).run()
    assert _words(_need_picker(screen2, "Vendor").value) == _words(second)

    _open(screen2, "bottle-sizes")
    _open(screen2, "vendors")

    assert _words(_need_picker(screen2, "County").value) == "STORY"
    assert _words(_need_picker(screen2, "Vendor").value) == _words(second)
