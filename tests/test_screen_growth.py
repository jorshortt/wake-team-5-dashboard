"""Issue #22: Screen 4, Growth and shrinkage, as Justin sees it on load.

These tests open the app, go to the "4. Growth and shrinkage" page the way a
viewer does (default settings: Latest year, Q3 2026, all counties), and read
the two ranked charts, the table of exact changes, and the headline tiles off
the page. Each figure is checked twice: against the value the spec's
acceptance criterion states, and against an independent SQL answer written
here that reaches it a different way (each store's revenue added up by
calendar quarter with date_trunc and half-open dates, straight from the sales
table with no joins, instead of the joined, BETWEEN-dated query in
dashboard/metrics.quarterly_change).
"""

import re
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from dashboard.metrics import read_sql

from test_screen_best_buyers import _bar_charts
from test_screen_vendors import _number, _page_text, _tiles, _words

APP = Path(__file__).resolve().parent.parent / "streamlit_app.py"

# Every store's revenue in Q3 2026, Q2 2026 and Q1 2026, by calendar quarter.
# A store is eligible when it had at least $5,000 in Q2 and some sales in Q3.
ELIGIBLE = """
    WITH q AS (
        SELECT s.store_no, date_trunc('quarter', s.ordered_on)::date AS qtr,
               SUM(s.sale_dollars) AS rev
        FROM sales s
        WHERE s.ordered_on >= DATE '2026-01-01' AND s.ordered_on < DATE '2026-10-01'
        GROUP BY 1, 2
    ), wide AS (
        SELECT store_no,
               MAX(rev) FILTER (WHERE qtr = DATE '2026-07-01') AS cur,
               MAX(rev) FILTER (WHERE qtr = DATE '2026-04-01') AS prev,
               MAX(rev) FILTER (WHERE qtr = DATE '2026-01-01') AS older
        FROM q GROUP BY store_no
    )
    SELECT w.store_no,
           (SELECT store_name FROM store st WHERE st.store_no = w.store_no) AS store_name,
           w.cur, w.prev, w.older,
           w.cur - w.prev AS dollars,
           (w.cur - w.prev) / w.prev AS pct,
           (w.prev - w.older) / NULLIF(w.older, 0) AS prior_pct
    FROM wide w
    WHERE w.prev >= 5000 AND w.cur IS NOT NULL
"""

NEWTON = "NEWTON QUICKSTOP / NEWTON"
HYVEE = "HY-VEE FAST AND FRESH #5 (7584) / URBANDALE"


@pytest.fixture(scope="module")
def independent(engine):
    """The eligible stores, the 10 biggest growers and the 10 biggest shrinkers, from SQL."""
    stores = read_sql(engine, ELIGIBLE)
    for col in ("cur", "prev", "older", "dollars", "pct", "prior_pct"):
        stores[col] = stores[col].astype(float)
    stores["store_name"] = stores["store_name"].map(_words)
    growers = (stores[stores["pct"] > 0]
               .sort_values(["pct", "store_no"], ascending=[False, True]).head(10))
    shrinkers = (stores[stores["pct"] < 0]
                 .sort_values(["pct", "store_no"], ascending=[True, True]).head(10))
    return stores, growers.reset_index(drop=True), shrinkers.reset_index(drop=True)


@pytest.fixture(scope="module")
def screen4(engine):
    """Screen 4 as it first loads, opened from the page menu with default filters."""
    app = AppTest.from_file(str(APP), default_timeout=120).run()
    assert not app.exception, f"The app raised an error on load: {app.exception}"
    # The menu's pages are functions, not files, so find Screen 4 by its web address.
    page = next(
        (h for h, info in app._registered_pages.items() if info.get("url_pathname") == "growth"),
        None,
    )
    assert page, "The page menu has no Growth and shrinkage page at /growth"
    app._page_hash = page
    app.run()
    assert not app.exception, f"Screen 4 raised an error on load: {app.exception}"
    return app


def _store(label) -> str:
    """A bar or table label as a store name: "Name (store 2521)" becomes "NAME"."""
    return re.sub(r" \(store \d+\)$", "", _words(label)).upper()


def _charts(app):
    """(growers, shrinkers): each as (store names, % changes as fractions), biggest change first."""
    charts = _bar_charts(app)  # page order, each largest value first
    if len(charts) < 2:
        pytest.fail(f"Screen 4 needs two ranked bar charts (growers, shrinkers); it shows {len(charts)}")
    (g_labels, g_values), (s_labels, s_values) = charts[0], charts[1]
    growers = ([_store(v) for v in g_labels], [float(v) for v in g_values])
    # A shrinker's biggest change is its most negative one, so read that chart the other way.
    shrinkers = ([_store(v) for v in reversed(s_labels)], [float(v) for v in reversed(s_values)])
    return growers, shrinkers


def _change_table(app):
    """The table of exact changes: {store name: (% change as a fraction, $ change)}."""
    tables = [element.value for element in app.dataframe] + [element.value for element in app.table]
    if not tables:
        pytest.fail("Screen 4 shows no table of exact changes (store, % change, $ change)")
    rows = {}
    for table in tables:
        table = table.reset_index()

        def column(want, skip=()):
            for col in table.columns:
                name = str(col).lower()
                if all(w in name for w in want) and not any(s in name for s in skip):
                    return col
            return None

        store = column(("store",), skip=("no", "%", "$"))
        pct = column(("%",), skip=("prior", "previous"))
        dollars = column(("$", "change"))
        if store is None or pct is None or dollars is None:
            continue
        for name, p, d in zip(table[store], table[pct], table[dollars]):
            p = _number(p)
            rows[_store(name)] = (p / 100 if abs(p) > 20 else p, _number(d))
    if not rows:
        pytest.fail("Screen 4's table needs columns for store, % change and $ change")
    return rows


def test_ac9_screen(screen4, independent):
    stores, growers, shrinkers = independent

    # The independent answers agree with AC-9 before we judge the screen.
    top = growers.iloc[0]
    assert top["store_name"] == NEWTON
    assert (round(top["prev"], 2), round(top["cur"], 2), round(top["dollars"], 2)) == (
        5287.16, 33799.13, 28511.97)
    assert f"{top['pct']:+.1%}" == "+539.3%"
    low = shrinkers.iloc[0]
    assert low["store_name"] == HYVEE
    assert (round(low["prev"], 2), round(low["cur"], 2), round(low["dollars"], 2)) == (
        20536.10, 124.50, -20411.60)
    assert f"{low['pct']:+.1%}" == "-99.4%"

    # The page says which quarter it shows.
    assert "Q3 2026" in _page_text(screen4), "Screen 4 does not name the quarter it shows (Q3 2026)"

    # AC-9: the grower chart leads with NEWTON QUICKSTOP at +539.3%, and the
    # shrinker chart with HY-VEE FAST AND FRESH #5 at -99.4%.
    (g_names, g_pcts), (s_names, s_pcts) = _charts(screen4)
    assert g_names[0] == NEWTON and round(g_pcts[0], 3) == 5.393
    assert s_names[0] == HYVEE and round(s_pcts[0], 3) == -0.994

    # Reconciliation: both charts list the independent top 10, in order, at the same changes.
    assert g_names == list(growers["store_name"])
    assert [round(v, 4) for v in g_pcts] == [round(v, 4) for v in growers["pct"]]
    assert s_names == list(shrinkers["store_name"])
    assert [round(v, 4) for v in s_pcts] == [round(v, 4) for v in shrinkers["pct"]]

    # AC-9: the table gives each store's exact dollar change beside its % change.
    table = _change_table(screen4)
    for name, pct, dollars in ((NEWTON, 5.393, 28511.97), (HYVEE, -0.994, -20411.60)):
        assert name in table, f"The table of changes does not list {name}"
        assert round(table[name][0], 3) == pct
        assert round(table[name][1], 2) == dollars

    # Reconciliation: every listed store's $ change equals the independent answer.
    expected = {r.store_name: round(r.dollars, 2) for r in growers.itertuples()}
    expected |= {r.store_name: round(r.dollars, 2) for r in shrinkers.itertuples()}
    assert {name: round(d, 2) for name, (_, d) in table.items()} == expected

    # Tiles: the top grower's and the top shrinker's % change.
    shown = [(m.label, m.value) for m in screen4.metric]
    assert any(str(m.value).lstrip("+") == "539.3%" for m in screen4.metric), (
        f"No tile shows the top grower's +539.3%; tiles on screen: {shown}"
    )
    _tiles(screen4, "-99.4%")


def test_ac10_screen(screen4, independent):
    stores, growers, shrinkers = independent

    # The independent answer agrees with AC-10 before we judge the screen.
    assert len(stores) == 1904

    # AC-10: the "Stores ranked" tile shows the 1,904 eligible stores.
    _tiles(screen4, "1,904")

    # AC-10: no store with less than $5,000 in Q2 2026 appears in either list.
    (g_names, _), (s_names, _) = _charts(screen4)
    shown = set(g_names) | set(s_names) | set(_change_table(screen4))
    eligible = set(stores["store_name"])
    small = shown - eligible
    assert not small, f"Stores under $5,000 in Q2 2026 (or with no Q3 sales) are listed: {small}"
    assert len(shown) == 20, f"Screen 4 should list 10 growers and 10 shrinkers; it lists {len(shown)}"


def test_ac19_screen(screen4, independent):
    stores, growers, shrinkers = independent

    # The independent answers agree with AC-19 before we judge the screen.
    hyvee = shrinkers.iloc[0]
    assert (round(hyvee["older"], 2), round(hyvee["prev"], 2)) == (18061.67, 20536.10)
    assert f"{hyvee['prior_pct']:+.1%}" == "+13.7%"
    newton = growers.iloc[0]
    assert newton["older"] != newton["older"]  # NaN: no Q1 2026 revenue
    gained, lost = growers["dollars"].sum(), shrinkers["dollars"].sum()
    assert (round(gained, 2), round(lost, 2), round(gained + lost, 2)) == (
        434336.78, -437017.59, -2680.81)

    # AC-19: the top shrinker's tile (-99.4%) shows its Q2 2026 change, +13.7%, beside it.
    tile = _tiles(screen4, "-99.4%")[0]
    assert tile.delta and "13.7%" in str(tile.delta) and str(tile.delta).startswith("+"), (
        f"The -99.4% tile needs HY-VEE's prior-quarter change (+13.7%); it shows {tile.delta!r}"
    )

    # AC-19: the top grower's tile (+539.3%) shows n/a: NEWTON had no Q1 2026 revenue.
    tops = [m for m in screen4.metric if str(m.value).lstrip("+") == "539.3%"]
    assert tops, f"No tile shows +539.3%; tiles on screen: {[(m.label, m.value) for m in screen4.metric]}"
    said = f"{tops[0].label} {tops[0].delta or ''}".lower()
    assert "n/a" in said, f"The +539.3% tile should say n/a for the prior quarter; it shows {said!r}"

    # AC-19: the page states what the growers added, what the shrinkers lost, and the net.
    text = _page_text(screen4) + " " + " ".join(f"{m.value} {m.delta or ''}" for m in screen4.metric)
    for amount in (gained, -lost, -(gained + lost)):
        assert f"${amount:,.0f}" in text, f"Screen 4 does not show ${amount:,.0f}"
    assert f"-${-(gained + lost):,.0f}" in text, "The net change (-$2,681) needs its minus sign"
