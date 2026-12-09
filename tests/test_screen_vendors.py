"""Issue #20: Screen 2, Vendors and category shares, as Justin sees it on load.

These tests open the app, go to the "2. Vendors" page the way a viewer does
(default settings: Latest year, Polk, the top vendor, its top category), and
read the charts, the table of exact values, and the headline tiles off the
page. Each figure is checked twice: against the value the spec's acceptance
criterion states, and against an independent SQL answer written here that
reaches it a different way (Polk's stores, the vendor and the category are
picked out by name in sub-queries, with half-open date ranges, instead of the
joins and BETWEEN dates in dashboard/metrics.py).
"""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from dashboard.metrics import read_sql

from conftest import scalar
from test_screen_best_buyers import _bar_charts

APP = Path(__file__).resolve().parent.parent / "streamlit_app.py"

# Latest year and the year before it, as half-open date ranges.
LATEST = "s.ordered_on >= DATE '2025-10-01' AND s.ordered_on < DATE '2026-10-01'"
PRIOR = "s.ordered_on >= DATE '2024-10-01' AND s.ordered_on < DATE '2025-10-01'"
IN_POLK = (
    "s.store_no IN (SELECT store_no FROM store WHERE county_fips = "
    "(SELECT county_fips FROM county WHERE county_name = 'POLK'))"
)
BY_DIAGEO = "s.vendor_number = (SELECT vendor_number FROM vendor WHERE vendor_name = 'DIAGEO AMERICAS')"
IN_CANADIAN = "s.category_code IN (SELECT category_code FROM category WHERE category_name = 'CANADIAN WHISKIES')"

# Polk revenue per vendor, for one year.
VENDORS = f"""
    SELECT s.vendor_number, SUM(s.sale_dollars) AS rev
    FROM sales s WHERE {{year}} AND {IN_POLK}
    GROUP BY s.vendor_number
"""

# DIAGEO AMERICAS' Canadian whiskies in Polk, store by store.
CANADIAN_BY_STORE = f"""
    SELECT (SELECT store_name FROM store st WHERE st.store_no = s.store_no) AS store_name,
           SUM(s.sale_dollars) AS dollars
    FROM sales s
    WHERE {LATEST} AND {IN_POLK} AND {BY_DIAGEO} AND {IN_CANADIAN}
    GROUP BY s.store_no
    ORDER BY dollars DESC
"""


@pytest.fixture(scope="module")
def screen2(engine):
    """Screen 2 as it first loads, opened from the page menu with default filters."""
    app = AppTest.from_file(str(APP), default_timeout=120).run()
    assert not app.exception, f"The app raised an error on load: {app.exception}"
    # The menu's pages are functions, not files, so find "2. Vendors" by its web address.
    page = next(
        (h for h, info in app._registered_pages.items() if info.get("url_pathname") == "vendors"),
        None,
    )
    assert page, "The page menu has no Vendors page at /vendors"
    app._page_hash = page
    app.run()
    assert not app.exception, f"Screen 2 raised an error on load: {app.exception}"
    return app


def _words(name) -> str:
    """A name with its spacing tidied (the database has "SAZERAC COMPANY  INC")."""
    return " ".join(str(name).split())


def _page_text(app) -> str:
    """Every headline, caption, note, and tile label on the page, as one string."""
    parts = []
    for kind in ("title", "header", "subheader", "caption", "markdown", "info"):
        parts += [str(element.value) for element in getattr(app, kind)]
    parts += [str(metric.label) for metric in app.metric]
    return _words("\n".join(parts))


def _tiles(app, value):
    """The headline tiles showing this value, or a failure naming what is shown."""
    found = [m for m in app.metric if m.value == value]
    if not found:
        shown = [(m.label, m.value) for m in app.metric]
        pytest.fail(f"No tile shows {value}; tiles on screen: {shown}")
    return found


def _number(value) -> float:
    """A table cell as a number: 0.1976 stays, "19.76%" becomes 0.1976, "$1,028,350.02" a float."""
    if isinstance(value, str):
        text = value.replace("$", "").replace(",", "").strip()
        return float(text[:-1]) / 100 if text.endswith("%") else float(text)
    return float(value)


def _share_table(app):
    """The table of exact values under the share chart: (store names, shares as fractions, dollars)."""
    tables = [element.value for element in app.dataframe] + [element.value for element in app.table]
    if not tables:
        pytest.fail("Screen 2 shows no table of exact values (store, share, $)")
    table = tables[0].reset_index()

    def column(*words, skip=()):
        for col in table.columns:
            name = str(col).lower()
            if any(w in name for w in words) and not any(s in name for s in skip):
                return col
        pytest.fail(f"The table needs a column for {words}; it has {list(table.columns)}")

    stores = [_words(v) for v in table[column("store", skip=("revenue", "$", "share", "no"))]]
    shares = [_number(v) for v in table[column("share", "%")]]
    if max(shares) > 1:  # shares written as 19.76 rather than 0.1976
        shares = [s / 100 for s in shares]
    dollars = [_number(v) for v in table[column("$", "revenue", "dollar", "sales", skip=("share",))]]
    return stores, shares, dollars


def test_ac5_screen(engine, screen2):
    # AC-5: the county defaults to Polk, and the page says so.
    assert "POLK" in _page_text(screen2).upper(), "Screen 2 does not name the county it shows (Polk)"

    charts = _bar_charts(screen2)
    assert charts, "Screen 2 shows no ranked bar chart of vendors"
    labels, values = charts[0]  # the first chart is the top 5 vendors (design.md, Screen 2)

    # AC-5: the top 5 vendors by revenue, in order, at the spec's values.
    assert [_words(v).upper() for v in labels] == [
        "DIAGEO AMERICAS",
        "SAZERAC COMPANY INC",
        "FIFTH GENERATION DISTILLED SPIRITS, INC.",
        "PERNOD RICARD USA",
        "JIM BEAM BRANDS",
    ]
    assert [round(float(v), 2) for v in values] == [
        19789950.42, 16271590.58, 7384110.02, 6516936.66, 6146462.00,
    ]

    # Reconciliation: the five bars equal an independent top 5 from the sales table.
    independent = read_sql(engine, f"""
        SELECT (SELECT vendor_name FROM vendor v WHERE v.vendor_number = t.vendor_number) AS vendor_name, rev
        FROM ({VENDORS.format(year=LATEST)} ORDER BY rev DESC LIMIT 5) t
        ORDER BY rev DESC
    """)
    assert [_words(v).upper() for v in labels] == [_words(v) for v in independent["vendor_name"]]
    assert [round(float(v), 2) for v in values] == [round(float(v), 2) for v in independent["rev"]]


def test_ac6_screen(engine, screen2):
    # AC-6: the vendor defaults to Polk's top vendor, DIAGEO AMERICAS.
    assert "DIAGEO AMERICAS" in _page_text(screen2).upper(), (
        "Screen 2 does not name the vendor it shows (DIAGEO AMERICAS)"
    )

    # AC-6: the shown category's store shares add up to 100% across the Polk
    # stores. (That every one of the vendor's categories adds up to 100% is
    # proven on the data layer by test_ac6_shares_sum_to_100, Issue #16.)
    stores, shares, _ = _share_table(screen2)
    assert sum(shares) == pytest.approx(1.0, abs=0.001)

    # Reconciliation: the table lists every Polk store that bought the category.
    independent = int(scalar(engine, f"SELECT COUNT(*) FROM ({CANADIAN_BY_STORE}) t"))
    assert independent == 309
    assert len(stores) == independent


def test_ac13_screen(engine, screen2):
    # AC-13: the category shown is the vendor's top one, CANADIAN WHISKIES.
    assert "CANADIAN WHISKIES" in _page_text(screen2).upper(), (
        "Screen 2 does not name the category it shows (CANADIAN WHISKIES)"
    )

    charts = _bar_charts(screen2)
    assert len(charts) >= 2, "Screen 2 needs a second bar chart: store shares of the category"
    labels, values = charts[1]  # the second chart is the store shares (design.md, Screen 2)

    # AC-13: the three biggest shares, in order, at the spec's values.
    top3 = ["HY-VEE #3 / BDI / DES MOINES", "CENTRAL CITY 2", "HY-VEE FOOD STORE / URBANDALE"]
    assert [_words(v).upper() for v in labels[:3]] == top3
    assert [round(float(v) * 100, 2) for v in values[:3]] == [19.76, 13.23, 5.36]

    # AC-13: the table gives the exact dollars, and they add up to the category's $5,203,003.44.
    stores, shares, dollars = _share_table(screen2)
    rows = sorted(zip(dollars, stores, shares), reverse=True)
    assert [r[1].upper() for r in rows[:3]] == top3
    assert [round(r[0], 2) for r in rows[:3]] == [1028350.02, 688611.74, 278926.68]
    assert [round(r[2] * 100, 2) for r in rows[:3]] == [19.76, 13.23, 5.36]
    assert round(sum(dollars), 2) == 5203003.44

    # Reconciliation: every row's dollars equal an independent store-by-store answer.
    independent = read_sql(engine, CANADIAN_BY_STORE)
    assert round(float(independent["dollars"].sum()), 2) == 5203003.44
    assert sorted(round(d, 2) for d in dollars) == sorted(round(float(d), 2) for d in independent["dollars"])


def test_ac15_screen(engine, screen2):
    # Independent answers, straight from the sales table.
    figures = read_sql(engine, f"""
        WITH cur AS ({VENDORS.format(year=LATEST)}),
             pri AS ({VENDORS.format(year=PRIOR)}),
             cur5 AS (SELECT rev FROM cur ORDER BY rev DESC LIMIT 5),
             pri5 AS (SELECT rev FROM pri ORDER BY rev DESC LIMIT 5)
        SELECT (SELECT AVG(rev) FROM cur5) AS avg5,
               (SELECT MAX(rev) FROM cur5) AS top1,
               (SELECT SUM(rev) FROM cur5) AS top5,
               (SELECT SUM(rev) FROM cur) AS total,
               (SELECT SUM(rev) FROM pri5) AS prior_top5,
               (SELECT SUM(rev) FROM pri) AS prior_total
    """).iloc[0]
    diageo_prior = float(scalar(
        engine, f"SELECT SUM(s.sale_dollars) FROM sales s WHERE {PRIOR} AND {IN_POLK} AND {BY_DIAGEO}"
    ))

    # The independent answers agree with AC-15 before we judge the screen.
    avg5, top1 = float(figures["avg5"]), float(figures["top1"])
    assert round(avg5, 2) == 11221809.94
    assert round(top1, 2) == 19789950.42
    assert round(float(figures["top5"]), 2) == 56109049.68
    assert round(float(figures["total"]), 2) == 97921341.59
    share = float(figures["top5"]) / float(figures["total"])
    prior_share = float(figures["prior_top5"]) / float(figures["prior_total"])
    assert f"{share:.1%}" == "57.3%" and f"{prior_share:.1%}" == "54.4%"
    assert round(diageo_prior, 2) == 20248687.54
    change = (top1 - diageo_prior) / diageo_prior
    assert f"{change:.1%}" == "-2.3%"

    # Two tiles show $19,789,950: the top vendor, and the chosen vendor (DIAGEO AMERICAS).
    money = _tiles(screen2, "$19,789,950")
    deltas = [str(m.delta or "") for m in money]

    # Tile: top vendor's revenue, against the 5-vendor average (+$8,568,140).
    assert any(d.startswith(f"+${top1 - avg5:,.0f}") for d in deltas), (
        f"No $19,789,950 tile compares with the 5-vendor average; deltas shown: {deltas}"
    )

    # Tile: the top 5's share of Polk revenue, against the prior year's own top 5.
    share_tile = _tiles(screen2, "57.3%")[0]
    assert share_tile.delta, "The top-5 share tile needs its prior-year comparison"
    assert share_tile.delta.startswith("+")  # the share rose from 54.4%
    assert "54.4%" in share_tile.delta

    # Tile: the vendor's Polk revenue, against its prior year (-2.3%).
    assert any(d.startswith("-") and "2.3%" in d for d in deltas), (
        f"No $19,789,950 tile compares with the vendor's prior year (-2.3%); deltas shown: {deltas}"
    )


def test_ac16_screen(engine, screen2):
    # Independent answers: DIAGEO AMERICAS in Polk, by category, from the sales table.
    figures = read_sql(engine, f"""
        SELECT COUNT(DISTINCT COALESCE(s.category_code::text, 'none')) AS categories,
               SUM(s.sale_dollars) AS vendor_rev,
               SUM(s.sale_dollars) FILTER (WHERE {IN_CANADIAN}) AS canadian
        FROM sales s
        WHERE {LATEST} AND {IN_POLK} AND {BY_DIAGEO}
    """).iloc[0]

    # The independent answers agree with AC-16 before we judge the screen.
    categories = int(figures["categories"])
    assert categories == 30
    assert round(float(figures["canadian"]), 2) == 5203003.44
    assert round(float(figures["vendor_rev"]), 2) == 19789950.42
    top_share = float(figures["canadian"]) / float(figures["vendor_rev"])
    assert f"{top_share:.1%}" == "26.3%"
    assert f"{1 / categories:.1%}" == "3.3%"

    # Tile: the top category's share of the vendor's Polk revenue, against the average share.
    tile = _tiles(screen2, "26.3%")[0]
    assert tile.delta, "The category tile needs its comparison with the average category share"
    assert tile.delta.startswith("+")  # 26.3% is above the 3.3% average
    assert "3.3%" in tile.delta
