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

# The Time period filter sits in the sidebar, above every screen's own content,
# so one choice carries across all four screens. It defaults to Latest year.
PERIOD = st.sidebar.radio("Time period", metrics.PERIODS, index=0)

# The other filters arrive later in Phase 4; until then every screen shows the defaults.
COUNTY = None  # all counties
VENDOR_COUNTY = "POLK"  # Screen 2 needs one county; it defaults to Polk
VENDOR = None  # the county's top vendor
SIZE_COUNTY = "POLK"  # Screen 3 needs one county; it defaults to Polk
QUARTER = metrics.quarter_choices(PERIOD)[-1]  # Screen 4: the latest complete quarter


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


@st.cache_data(ttl=600)
def load_bottle_sizes(period, county):
    return metrics.bottle_size_units(db.get_engine(), period, county)


@st.cache_data(ttl=600)
def load_bottle_size_tiles(period, county):
    return metrics.bottle_size_tiles(db.get_engine(), period, county)


@st.cache_data(ttl=600)
def load_quarterly_change(period, quarter, county):
    return metrics.quarterly_change(db.get_engine(), period, quarter, county)


def selection_note(metric: str, period: str, county: str | None) -> str:
    """The caption under a headline: the metric, its period, and its filters."""
    start, end = metrics.period_bounds(period)
    where = county or "all counties"
    return f"{metric}, {period} ({start:%b %d, %Y} to {end:%b %d, %Y}), {where}"


def quarter_note(quarter: str, previous: str, where: str) -> str:
    """The caption under Screen 4's chart headlines: the metric, the quarters, and the filters."""
    return (f"Revenue (net of returns) % change, {quarter} vs {previous}, {where}; "
            f"stores with {charts.fmt(metrics.MIN_PREVIOUS_QUARTER_REVENUE, 'money')}+ in {previous}")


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


def size_label(size_ml) -> str:
    """A bottle size as it reads on the chart: 750 mL, 1000 mL, 1.5 mL."""
    return f"{float(size_ml):g} mL"


def bottle_sizes():
    st.title("Bottle sizes")
    county = SIZE_COUNTY.title()
    sizes = load_bottle_sizes(PERIOD, SIZE_COUNTY)
    if sizes.empty:
        charts.nothing_to_show()
        return

    tiles = load_bottle_size_tiles(PERIOD, SIZE_COUNTY).iloc[0]
    top, second = size_label(tiles["top_size_ml"]), None
    charts.headline(f"{top} is the best-selling bottle size in {county}")

    # A county with one size has no second place; "All available data" has no prior year.
    has_second = tiles["lead_units"] is not None
    prior_share = tiles["prior_top_share"]
    has_prior = prior_share is not None
    if has_second:
        second = size_label(tiles["second_size_ml"])
    charts.kpi_row([
        {"label": f"Top size units ({top})", "value": tiles["top_units"], "kind": "count",
         "delta": tiles["lead_units"] if has_second else None, "versus": "vs 2nd place"},
        {"label": "Top size share of units", "value": tiles["top_share"], "kind": "percent",
         "delta": tiles["top_share"] - prior_share if has_prior else None,
         # The change is often a fraction of a point, so name last year's share too.
         "versus": f"vs {charts.fmt(prior_share, 'percent')} prior year" if has_prior else None},
        *([{"label": f"Top size lead over 2nd place ({second})",
            "value": tiles["lead_units"], "kind": "count"}] if has_second else []),
    ])

    # "Twice any other size" is only true when the top size sells at least double the runner-up.
    if has_second and tiles["top_units"] >= 2 * tiles["second_units"]:
        sells = f"{top} sells {tiles['top_units'] / 1e6:.1f}M bottles, twice any other size"
    else:
        lead = f", {charts.fmt(tiles['lead_units'], 'count')} more than {second}" if has_second else ""
        sells = f"{top} sells {charts.fmt(tiles['top_units'], 'count')} bottles in {county}{lead}"
    charts.headline(
        sells,
        selection_note("Units (bottles, net of returns)", PERIOD, county),
    )
    st.markdown("**Which bottle size (mL) sells the most units in each county?**")
    charts.show(charts.ranked_bar(
        sizes.assign(size=sizes["bottle_volume_ml"].map(size_label)), "size", "units", kind="count",
    ))


def count_word(n: int) -> str:
    """A small count as a headline opens with it: 10 becomes "Ten"."""
    words = ["No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten"]
    return words[n] if n < len(words) else f"{n:,}"


def growth():
    st.title("Growth and shrinkage")
    change = load_quarterly_change(PERIOD, QUARTER, COUNTY)
    growers, shrinkers = change["growers"], change["shrinkers"]
    where = COUNTY or "all counties"
    # The first quarter of the data has no quarter before it, so no store is eligible.
    if change["eligible_stores"] == 0:
        charts.nothing_to_show(f"{QUARTER} in {where}")
        return

    previous = metrics.previous_quarter_label(QUARTER)
    takeaway = []
    if not growers.empty:
        takeaway.append(f"{growers.iloc[0]['store_name']} grew most in {QUARTER}")
    if not shrinkers.empty:
        takeaway.append(f"{shrinkers.iloc[0]['store_name']} fell most")
    charts.headline("; ".join(takeaway))

    def top_tile(stores, label):
        """The top store's % change, against its own change the quarter before."""
        top = stores.iloc[0]
        prior = top["prior_quarter_pct_change"]
        return {"label": label, "value": top["pct_change"], "kind": "change",
                "delta": None if pd.isna(prior) else prior, "versus": f"in {previous}",
                # Gray, not green or red: a rise the quarter before is context, not good news.
                "neutral": True}

    tiles = [{"label": "Stores ranked", "value": change["eligible_stores"], "kind": "count"}]
    if not growers.empty:
        tiles.append(top_tile(growers, "Top grower % change"))
    if not shrinkers.empty:
        tiles.append(top_tile(shrinkers, "Top shrinker % change"))
    tiles.append({"label": "Net $ change, listed stores", "value": change["net_dollar_change"],
                  "kind": "money"})
    charts.kpi_row(tiles)

    note = quarter_note(QUARTER, previous, where)
    sections = (
        (growers, "grew", "Which 10 stores grew the most?", {"color": charts.ACCENT}),
        (shrinkers, "shrank", "Which 10 stores shrank the most?",
         {"color": charts.NEGATIVE, "smallest": True}),
    )
    for stores, verb, question, style in sections:
        if stores.empty:
            charts.nothing_to_show(f"stores that {verb} in {QUARTER}, {where}")
            continue
        top = charts.fmt(stores.iloc[0]["pct_change"], "change")
        charts.headline(f"{count_word(len(stores))} stores {verb} by up to {top} in {QUARTER}", note)
        st.markdown(f"**{question}**")
        charts.show(charts.ranked_bar(stores, "store_name", "pct_change", kind="change",
                                        key="store_no", key_word="store", **style))

    gained, lost = growers["dollar_change"].sum(), shrinkers["dollar_change"].sum()
    charts.headline(
        f"Growers added {charts.fmt(gained, 'money')}, shrinkers lost {charts.fmt(-lost, 'money')}",
        note,
    )
    st.markdown("**By how many dollars did each store change?**")
    listed = pd.concat([growers, shrinkers], ignore_index=True)
    charts.table(
        listed[["store_name", "pct_change", "dollar_change"]].rename(columns={
            "store_name": "Store", "pct_change": "% change", "dollar_change": "$ change",
        }),
        {"% change": "percent", "$ change": "money"},
    )


pages = st.navigation([
    st.Page(best_buyers, title="1. Best buyers", url_path="best-buyers", default=True),
    st.Page(vendors, title="2. Vendors", url_path="vendors"),
    st.Page(bottle_sizes, title="3. Bottle sizes", url_path="bottle-sizes"),
    st.Page(growth, title="4. Growth and shrinkage", url_path="growth"),
])
pages.run()
