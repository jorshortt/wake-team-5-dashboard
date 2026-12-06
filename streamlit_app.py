"""The dashboard's screens. Run it with:  streamlit run streamlit_app.py

Every query lives in dashboard/metrics.py and every headline, tile, and chart
is drawn with dashboard/charts.py, as design.md draws each screen.

Rule for a public app on a shared login: no box where a viewer can type SQL.
Filters (dropdowns, sliders, dates) pass values to the queries as parameters.
"""

import streamlit as st

from dashboard import charts, db, metrics

st.set_page_config(page_title="Prairie States Spirits: Sales", layout="wide")

# Filters arrive in Phase 4; until then every screen shows the defaults.
PERIOD = metrics.LATEST_YEAR
COUNTY = None  # all counties


# Cached for ten minutes: every viewer shares one answer instead of each
# sending the same query to the server.
@st.cache_data(ttl=600)
def load_store_revenue(period, county):
    return metrics.store_revenue(db.get_engine(), period, county)


@st.cache_data(ttl=600)
def load_store_units(period, county):
    return metrics.store_units(db.get_engine(), period, county)


@st.cache_data(ttl=600)
def load_store_tiles(period, county):
    return metrics.store_tiles(db.get_engine(), period, county)


def selection_note(metric: str, period: str, county: str | None) -> str:
    """The caption under a headline: the metric, its period, and its filters."""
    start, end = metrics.period_bounds(period)
    where = county or "all counties"
    return f"{metric}, {period} ({start:%b %d, %Y} to {end:%b %d, %Y}), {where}"


def best_buyers():
    st.title("Best buyers")
    revenue = load_store_revenue(PERIOD, COUNTY)
    if revenue.empty:
        charts.nothing_to_show()
        return

    best = revenue.iloc[0]
    charts.headline(
        f"{best['store_name']} is our best buyer at {charts.fmt(best['revenue'], 'money')}"
    )
    tiles = load_store_tiles(PERIOD, COUNTY).iloc[0]
    # "All available data" has no prior year: the share tile then has no comparison.
    prior_share = tiles["prior_top10_share"]
    has_prior = prior_share is not None
    charts.kpi_row([
        {"label": "Top store revenue", "value": tiles["top_store_revenue"], "kind": "money",
         "delta": tiles["top_store_revenue"] - tiles["top10_avg_revenue"],
         "versus": "vs top-10 average"},
        {"label": "Top 10 share of revenue", "value": tiles["top10_share"], "kind": "percent",
         "delta": tiles["top10_share"] - prior_share if has_prior else None,
         # The change is often under 0.1 points, so name last year's share too.
         "versus": f"vs {charts.fmt(prior_share, 'percent')} prior year" if has_prior else None},
        {"label": "Stores in selection", "value": tiles["stores_in_selection"], "kind": "count"},
        {"label": "Top store units", "value": tiles["top_store_units"], "kind": "count",
         "delta": tiles["top_store_units"] - tiles["top10_avg_units"],
         "versus": "vs top-10 average"},
    ])

    top10 = revenue.head(10)
    charts.headline(
        f"Ten stores bought {charts.fmt(top10['revenue'].sum(), 'money')} of our revenue",
        selection_note("Revenue (net of returns)", PERIOD, COUNTY),
    )
    st.markdown("**Which 10 stores are our best buyers by total revenue?**")
    charts.show(charts.ranked_bar(revenue, "store_name", "revenue", kind="money",
                                    key="store_no", key_word="store"))

    units = load_store_units(PERIOD, COUNTY)
    charts.headline(
        f"The top 10 stores bought {charts.fmt(units.head(10)['units'].sum(), 'count')} bottles",
        selection_note("Units (bottles, net of returns)", PERIOD, COUNTY),
    )
    st.markdown("**Which 10 stores are our best buyers by units?**")
    charts.show(charts.ranked_bar(units, "store_name", "units", kind="count",
                                    key="store_no", key_word="store"))


def coming_soon(title: str, issue: int):
    """A screen whose Issue is not built yet, so the menu has somewhere to go."""
    def page():
        st.title(title)
        st.info(f"This screen is on its way (Issue #{issue}).")
    page.__name__ = f"screen_{issue}"
    return page


pages = st.navigation([
    st.Page(best_buyers, title="1. Best buyers", url_path="best-buyers", default=True),
    st.Page(coming_soon("Vendors and category shares", 20), title="2. Vendors", url_path="vendors"),
    st.Page(coming_soon("Bottle sizes", 21), title="3. Bottle sizes", url_path="bottle-sizes"),
    st.Page(coming_soon("Growth and shrinkage", 22), title="4. Growth and shrinkage", url_path="growth"),
])
pages.run()
