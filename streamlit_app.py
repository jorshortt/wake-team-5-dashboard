"""The dashboard's screens. Run it with:  streamlit run streamlit_app.py

Every query lives in dashboard/metrics.py and every headline, tile, and chart
is drawn with dashboard/charts.py, as design.md draws each screen.

Rule for a public app on a shared login: no box where a viewer can type SQL.
Filters (dropdowns, sliders, dates) pass values to the queries as parameters.
"""

import pandas as pd
import streamlit as st

from dashboard import charts, db, metrics

st.set_page_config(page_title="Prairie States Spirits: Sales", layout="wide")

# Filters arrive in Phase 4; until then every screen shows the defaults.
PERIOD = metrics.LATEST_YEAR
COUNTY = None  # all counties
VENDOR_COUNTY = "POLK"  # Screen 2 needs one county; it defaults to Polk
VENDOR = None  # the county's top vendor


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


@st.cache_data(ttl=600)
def load_top_vendors(period, county):
    return metrics.top_vendors(db.get_engine(), period, county)


@st.cache_data(ttl=600)
def load_vendor_tiles(period, county, vendor):
    return metrics.vendor_tiles(db.get_engine(), period, county, vendor)


@st.cache_data(ttl=600)
def load_category_store_shares(period, county, vendor):
    return metrics.category_store_shares(db.get_engine(), period, county, vendor)


@st.cache_data(ttl=600)
def load_category_tiles(period, county, vendor):
    return metrics.category_tiles(db.get_engine(), period, county, vendor)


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


def top_category_stores(shares: pd.DataFrame) -> pd.DataFrame:
    """The store rows of the vendor's top category (categories come highest-revenue first).

    Lines with no category code form one group, so a missing code is matched too.
    """
    code = shares.iloc[0]["category_code"]
    same = shares["category_code"].isna() if pd.isna(code) else shares["category_code"] == code
    return shares[same]


def vendors():
    st.title("Vendors and category shares")
    county = VENDOR_COUNTY.title()
    top5 = load_top_vendors(PERIOD, VENDOR_COUNTY)
    if top5.empty:
        charts.nothing_to_show()
        return

    tiles = load_vendor_tiles(PERIOD, VENDOR_COUNTY, VENDOR).iloc[0]
    # Pass the vendor number on, so the later loaders don't each look up the top vendor again.
    vendor_number = tiles["vendor_number"]
    cat = load_category_tiles(PERIOD, VENDOR_COUNTY, vendor_number).iloc[0]
    vendor = tiles["vendor_name"]
    charts.headline(
        f"In {county}, {top5.iloc[0]['vendor_name']} leads vendors with "
        f"{charts.fmt(top5.iloc[0]['revenue'], 'money')}"
    )
    # "All available data" has no prior year: those tiles then have no comparison.
    prior_share = tiles["prior_top5_share"]
    change = tiles["vendor_change_pct"]
    charts.kpi_row([
        {"label": "Top vendor revenue", "value": tiles["top_vendor_revenue"], "kind": "money",
         "delta": tiles["top_vendor_revenue"] - tiles["top5_avg_revenue"],
         "versus": "vs 5-vendor average"},
        {"label": "Top 5 share of county revenue", "value": tiles["top5_share"], "kind": "percent",
         "delta": tiles["top5_share"] - prior_share if prior_share is not None else None,
         "versus": f"vs {charts.fmt(prior_share, 'percent')} prior year" if prior_share is not None else None},
        {"label": f"{vendor} revenue in {county}", "value": tiles["vendor_revenue"], "kind": "money",
         "delta": tiles["vendor_revenue"] - tiles["prior_vendor_revenue"] if change is not None else None,
         # The dollar change alone hides how big it is; give the percent too.
         "versus": f"({change:+.1%}) vs prior year" if change is not None else None},
        {"label": f"Top category share ({cat['top_category_name']})",
         "value": cat["top_category_share"], "kind": "percent",
         "delta": cat["top_category_share"] - cat["average_category_share"],
         "versus": f"vs {charts.fmt(cat['average_category_share'], 'percent')} average category"},
    ])

    charts.headline(
        f"Five vendors earn {charts.fmt(top5['revenue'].sum(), 'money')} in {county}",
        selection_note("Revenue (net of returns)", PERIOD, county),
    )
    st.markdown("**Which 5 vendors have the highest revenue in each county?**")
    charts.show(charts.ranked_bar(top5, "vendor_name", "revenue", kind="money", top=5))

    shares = load_category_store_shares(PERIOD, VENDOR_COUNTY, vendor_number)
    if shares.empty:
        charts.nothing_to_show()
        return
    stores = top_category_stores(shares)
    # Sentence case for the category; vendor names stay as they read on the bars.
    category = str(stores.iloc[0]["category_name"]).capitalize()
    owner = f"{vendor}'" if vendor.endswith("S") else f"{vendor}'s"
    lead = stores.head(3)
    count = {1: "One store takes", 2: "Two stores take", 3: "Three stores take"}[len(lead)]
    charts.headline(
        f"{count} {charts.fmt(lead['share'].sum(), 'percent')} of {owner} {category} in {county}",
        selection_note(f"Share of {owner} {category} revenue (net of returns)", PERIOD, county),
    )
    st.markdown(
        "**For each vendor, what share of its revenue in each category goes to each store?**"
    )
    charts.show(charts.ranked_bar(stores, "store_name", "share", kind="percent",
                                    key="store_no", key_word="store"))
    st.caption(f"Every {county} store that bought {owner} {category}, with exact values")
    charts.table(
        stores[["store_name", "share", "store_revenue"]].rename(columns={
            "store_name": "Store", "share": "Share", "store_revenue": "Revenue ($)",
        }),
        {"Share": "percent", "Revenue ($)": "money"},
    )


def coming_soon(title: str, issue: int):
    """A screen whose Issue is not built yet, so the menu has somewhere to go."""
    def page():
        st.title(title)
        st.info(f"This screen is on its way (Issue #{issue}).")
    page.__name__ = f"screen_{issue}"
    return page


pages = st.navigation([
    st.Page(best_buyers, title="1. Best buyers", url_path="best-buyers", default=True),
    st.Page(vendors, title="2. Vendors", url_path="vendors"),
    st.Page(coming_soon("Bottle sizes", 21), title="3. Bottle sizes", url_path="bottle-sizes"),
    st.Page(coming_soon("Growth and shrinkage", 22), title="4. Growth and shrinkage", url_path="growth"),
])
pages.run()
