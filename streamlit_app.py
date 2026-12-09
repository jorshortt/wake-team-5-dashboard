"""The dashboard's screens. Run it with:  streamlit run streamlit_app.py

Every query lives in dashboard/metrics.py and every headline, tile, and chart
is drawn with dashboard/charts.py, as design.md draws each screen.

Rule for a public app on a shared login: no box where a viewer can type SQL.
Filters (dropdowns, sliders, dates) pass values to the queries as parameters.
"""

import re
from pathlib import Path

import pandas as pd
import streamlit as st

from dashboard import charts, db, metrics

st.set_page_config(page_title="Prairie States Spirits: Sales", layout="wide")

BRIEF = Path(__file__).parent / "briefs" / "stakeholder-email.md"
ASSETS = Path(__file__).parent / "assets"

# The bottle from the logo, small, at the top of the sidebar on every screen.
st.logo(str(ASSETS / "logo-bottle.png"), size="large")
charts.brand()

# Screens 2 and 3 have county, vendor, and category pickers (below); Screens 1 and 4
# have a County filter that opens on all counties.
ALL_COUNTIES = "All counties"
DEFAULT_COUNTY = "POLK"  # Screens 2 and 3 open on Polk


def titled(rows: pd.DataFrame, *columns: str) -> pd.DataFrame:
    """The same rows, with names (the store's, unless told) written like book titles, not in capitals."""
    return rows.assign(**{c: rows[c].map(charts.display_name) for c in columns or ("store_name",)})


# Cached for ten minutes: every viewer shares one answer instead of each
# sending the same query to the server.
@st.cache_data(ttl=600)
def load_store_revenue(period, county):
    return titled(metrics.store_revenue(db.get_engine(), period, county))


@st.cache_data(ttl=600)
def load_prior_store_revenue(period, county):
    return titled(metrics.prior_store_revenue(db.get_engine(), period, county))


@st.cache_data(ttl=600)
def load_store_units(period, county):
    return titled(metrics.store_units(db.get_engine(), period, county))


@st.cache_data(ttl=600)
def load_store_tiles(period, county):
    return metrics.store_tiles(db.get_engine(), period, county)


@st.cache_data(ttl=600)
def load_top10_declines(period):
    return metrics.top10_declines(db.get_engine(), period)


@st.cache_data(ttl=600)
def load_county_choices():
    return metrics.county_choices(db.get_engine())


@st.cache_data(ttl=600)
def load_vendor_choices(period, county):
    return titled(metrics.vendor_choices(db.get_engine(), period, county), "vendor_name")


@st.cache_data(ttl=600)
def load_category_choices(period, county, vendor):
    return titled(metrics.category_choices(db.get_engine(), period, county, vendor), "category_name")


@st.cache_data(ttl=600)
def load_top_vendors(period, county):
    return titled(metrics.top_vendors(db.get_engine(), period, county), "vendor_name")


@st.cache_data(ttl=600)
def load_vendor_tiles(period, county, vendor):
    return titled(metrics.vendor_tiles(db.get_engine(), period, county, vendor), "vendor_name")


@st.cache_data(ttl=600)
def load_category_store_shares(period, county, vendor):
    return titled(metrics.category_store_shares(db.get_engine(), period, county, vendor),
                  "store_name", "category_name")


@st.cache_data(ttl=600)
def load_category_tiles(period, county, vendor):
    return titled(metrics.category_tiles(db.get_engine(), period, county, vendor), "top_category_name")


@st.cache_data(ttl=600)
def load_bottle_sizes(period, county):
    return metrics.bottle_size_units(db.get_engine(), period, county)


@st.cache_data(ttl=600)
def load_bottle_size_tiles(period, county):
    return metrics.bottle_size_tiles(db.get_engine(), period, county)


@st.cache_data(ttl=600)
def load_quarterly_change(period, quarter, county):
    change = metrics.quarterly_change(db.get_engine(), period, quarter, county)
    return {**change, "growers": titled(change["growers"]), "shrinkers": titled(change["shrinkers"])}


def selection_note(metric: str, period: str, county: str | None) -> str:
    """The caption under a headline: the metric, its period, and its filters."""
    start, end = metrics.period_bounds(period)
    where = county.title() if county else "all counties"
    return f"{metric}, {period} ({start:%b %d, %Y} to {end:%b %d, %Y}), {where}"


def quarter_note(quarter: str, previous: str, where: str) -> str:
    """The caption under Screen 4's chart headlines: the metric, the quarters, and the filters."""
    return (f"Revenue (net of returns) % change, {quarter} vs {previous}, {where}; "
            f"stores with {charts.fmt(metrics.MIN_PREVIOUS_QUARTER_REVENUE, 'money')}+ in {previous}")


def remembered_selectbox(label: str, options: list, key: str, default=None, can_clear=True, **kwargs):
    """A sidebar choice box that remembers its pick while the viewer visits other screens.

    Streamlit forgets a box's value on any run where the box is not drawn, so
    the pick is also saved under a plain session entry and put back on return.
    A saved pick that is no longer on offer falls back to `default`. With
    `can_clear=False` an emptied box also falls back to `default`.
    """
    saved = st.session_state.setdefault("remembered_picks", {})
    if key not in st.session_state:
        pick = saved.get(key, default)
        st.session_state[key] = pick if pick in options else default
    value = st.sidebar.selectbox(label, options, index=None, key=key, **kwargs)
    if value is None and not can_clear:
        value = default
    saved[key] = value
    return value


def county_picker(screen: str) -> str | None:
    """The sidebar County picker: one real county, Polk to start, no "all counties".

    Shown in sentence case ("Polk"); the county's database spelling ("POLK") comes
    back for the queries. A viewer may clear it; the screen then asks for a county
    (returns None). Each screen keeps its own choice.
    """
    names = {name.title(): name for name in load_county_choices()["county_name"]}
    start = DEFAULT_COUNTY.title() if DEFAULT_COUNTY in names.values() else None
    shown = remembered_selectbox("County (one)", list(names), f"county|{screen}",
                                 default=start, placeholder="Choose a county")
    return names.get(shown)


def county_filter(screen: str) -> str | None:
    """The sidebar County filter for Screens 1 and 4: "All counties" or one county.

    Returns the county's database spelling ("POLK"), or None for all counties.
    The box cannot be emptied; an emptied box goes back to all counties.
    """
    names = {name.title(): name for name in load_county_choices()["county_name"]}
    shown = remembered_selectbox("County", [ALL_COUNTIES, *names], f"county-filter|{screen}",
                                 default=ALL_COUNTIES, can_clear=False, placeholder=ALL_COUNTIES)
    return names.get(shown)


def quarter_picker(screen: str) -> str:
    """The sidebar Quarter picker for Screen 4, listing the quarters of the chosen time period.

    Opens on the latest complete quarter. The box cannot be emptied; an emptied box
    goes back to the latest quarter. Each time period keeps its own pick.
    """
    quarters = metrics.quarter_choices(PERIOD)
    return remembered_selectbox("Quarter", quarters, f"quarter|{screen}|{PERIOD}",
                                default=quarters[-1], can_clear=False, placeholder=quarters[-1])


def labelled_choices(names: list[str], ids: list[str]) -> dict[str, str]:
    """Picker label -> id. A name shared by two ids gets its id added so each stays distinct."""
    shared = {n for n in names if names.count(n) > 1}
    return {(f"{n} ({i})" if n in shared else n): i for n, i in zip(names, ids)}


def period_filter() -> str:
    """The sidebar Time period filter: one choice for all four screens, Latest year to start.

    The cover does not draw it, and Streamlit forgets a filter that is not drawn,
    so the choice is also saved and put back on return.
    """
    if "period" not in st.session_state:
        st.session_state["period"] = st.session_state.get("saved_period", metrics.PERIODS[0])
    st.session_state["saved_period"] = st.sidebar.radio("Time period", metrics.PERIODS, key="period")
    return st.session_state["saved_period"]


def cover():
    """Where the app opens: the point in one line, beside the stakeholder brief, word for word."""
    tiles = load_store_tiles(metrics.PERIODS[0], None).iloc[0]
    left, right = st.columns([5, 6], gap="large")
    with left:
        st.image(str(ASSETS / "logo.png"), width=360)
        st.markdown("Database: **prairie_spirits**")
        declines = load_top10_declines(metrics.PERIODS[0]).iloc[0]
        fewer = int(declines["stores"])
        share = f"Ten stores bring in {charts.fmt(tiles['top10_share'], 'percent')} of our revenue."
        if fewer:
            charts.statement(f"{count_word(fewer)} of our ten best buyers bought less this year.",
                             "Call them first." if fewer > 1 else "Call it first.")
            who = f"The {count_word(fewer).lower()} that bought less are" if fewer > 1 else "The one that bought less is"
            share += f" {who} down {charts.fmt(declines['dollars_lost'], 'money')} from the year before."
        else:
            charts.statement(share, "Start there.")
        start, end = metrics.period_bounds(metrics.PERIODS[0])
        st.caption(f"{share if fewer else ''} Out of {charts.fmt(tiles['stores_in_selection'], 'count')} Iowa stores that bought from us, "
                   f"{start:%b %d, %Y} to {end:%b %d, %Y}. Revenue is net of returns.")
        st.page_link(BEST_BUYERS, label="**See the ten stores**", icon=":material/arrow_forward:")
    # Read from the file, so the cover always shows the brief exactly as it was written.
    heading, letter = BRIEF.read_text(encoding="utf-8").split(chr(10), 1)
    with right.container(border=True, key="brief"):
        st.caption(heading.lstrip("# "))
        st.markdown(letter.strip())


def year_over_year(top10: pd.DataFrame, county: str | None) -> None:
    """Screen 1: the top 10 stores by this year's revenue, each against its own last year."""
    prior = load_prior_store_revenue(PERIOD, county).set_index("store_no")["revenue"].astype(float)
    pairs = top10.assign(revenue=top10["revenue"].astype(float),
                         prior=top10["store_no"].map(prior.where(prior > 0)).astype(float))
    gain = (pairs["revenue"] - pairs["prior"]).dropna()
    focus, title = None, f"None of our top {len(pairs)} bought more than last year"
    if not gain.empty and gain.max() > 0:
        best = pairs.loc[gain.idxmax()]
        focus = best["store_no"]
        title = (f"{best['store_name']} grew the most among our top {len(pairs)} "
                 f"(+{charts.short(gain.max(), money=True)})")
    charts.headline(title, selection_note(
        "Revenue (net of returns), last year in gray above this year in blue", PERIOD, county))
    st.markdown("**Which 10 stores are our best buyers by total revenue?**")
    charts.show(charts.year_pairs(pairs, focus))


def best_buyers():
    st.title("Best buyers")
    county = county_filter("best-buyers")
    revenue = load_store_revenue(PERIOD, county)
    if revenue.empty:
        charts.nothing_to_show(f"{PERIOD} in {county.title() if county else 'all counties'}")
        return

    best = revenue.iloc[0]
    charts.headline(
        f"{best['store_name']} is our best buyer at {charts.short(best['revenue'], money=True)}"
    )
    tiles = load_store_tiles(PERIOD, county).iloc[0]
    # "All available data" has no prior year: the share tile then has no comparison.
    prior_share = tiles["prior_top10_share"]
    has_prior = prior_share is not None
    charts.kpi_row([
        {"label": "Top store revenue", "value": tiles["top_store_revenue"], "kind": "money",
         "delta": tiles["top_store_revenue"] - tiles["top10_avg_revenue"],
         "versus": "vs top-10 average", "neutral": True},
        {"label": "Top 10 share of revenue", "value": tiles["top10_share"], "kind": "percent",
         "delta": tiles["top10_share"] - prior_share if has_prior else None,
         # The change is often under 0.1 points, so name last year's share too.
         "versus": f"vs {charts.fmt(prior_share, 'percent')} prior year" if has_prior else None},
        {"label": "Stores in selection", "value": tiles["stores_in_selection"], "kind": "count",
         "note": f"of {charts.fmt(tiles['all_stores'], 'count')} stores in "
                 f"{f'{county.title()} County' if county else 'Iowa'}"},
        {"label": "Top store units", "value": tiles["top_store_units"], "kind": "count",
         "delta": tiles["top_store_units"] - tiles["top10_avg_units"],
         "versus": "vs top-10 average", "neutral": True},
    ])

    top10 = revenue.head(10)

    def revenue_bars():
        charts.headline(
            f"Ten stores bought {charts.short(top10['revenue'].sum(), money=True)} of our revenue",
            selection_note("Revenue (net of returns)", PERIOD, county),
        )
        st.markdown("**Which 10 stores are our best buyers by total revenue?**")
        charts.show(charts.ranked_bar(revenue, "store_name", "revenue", kind="money",
                                        key="store_no", key_word="store"))

    # With a prior year, the year-over-year pairs lead and the plain bars go to the appendix.
    has_prior_year = metrics.prior_period_bounds(PERIOD) is not None
    if has_prior_year:
        year_over_year(top10, county)
    else:
        revenue_bars()
        st.caption("Comparing each store with last year needs the Latest year view; choose it in the sidebar.")

    units = load_store_units(PERIOD, county)
    charts.headline(
        f"The top 10 stores bought {charts.short(units.head(10)['units'].sum())} bottles",
        selection_note("Units (bottles, net of returns)", PERIOD, county),
    )
    st.markdown("**Which 10 stores are our best buyers by units?**")
    charts.show(charts.ranked_bar(units, "store_name", "units", kind="count",
                                    key="store_no", key_word="store"))
    if has_prior_year:
        with st.expander("Appendix: top 10 stores by revenue, this year only"):
            revenue_bars()


def category_stores(shares: pd.DataFrame, code) -> pd.DataFrame:
    """The store rows of one category.

    Lines with no category code form one group, so a missing code is matched too.
    """
    same = shares["category_code"].isna() if pd.isna(code) else shares["category_code"] == code
    return shares[same]


def vendors():
    st.title("Vendors and category shares")
    county_name = county_picker("vendors")
    if county_name is None:
        st.info("Choose a county in the sidebar to see its vendors.")
        return
    county = county_name.title()
    top5 = load_top_vendors(PERIOD, county_name)
    if top5.empty:
        charts.nothing_to_show()
        return

    # Vendor and category start on the county's top vendor and that vendor's top
    # category. Keys name the choice they depend on, so changing the county (or
    # vendor) brings back fresh defaults instead of a stale pick.
    vendor_rows = load_vendor_choices(PERIOD, county_name)
    vendor_labels = labelled_choices(vendor_rows["vendor_name"].tolist(),
                                     vendor_rows["vendor_number"].astype(str).tolist())
    picked_vendor = remembered_selectbox("Vendor", list(vendor_labels), f"vendor|{PERIOD}|{county_name}",
                                         default=next(iter(vendor_labels)), can_clear=False)
    vendor_number = vendor_labels[picked_vendor]

    category_rows = load_category_choices(PERIOD, county_name, vendor_number)
    category_labels = labelled_choices(category_rows["category_name"].tolist(),
                                       category_rows["category_code"].astype(str).tolist())
    picked_category = remembered_selectbox(
        "Category", list(category_labels), f"category|{PERIOD}|{county_name}|{vendor_number}",
        default=next(iter(category_labels)), can_clear=False)
    # The picker returns a label; the row in the same position holds that category's real code
    # (which is empty for sales lines with no category).
    picked_row = list(category_labels).index(picked_category)
    category_code = category_rows.iloc[picked_row]["category_code"]

    tiles = load_vendor_tiles(PERIOD, county_name, vendor_number).iloc[0]
    cat = load_category_tiles(PERIOD, county_name, vendor_number).iloc[0]
    vendor = tiles["vendor_name"]
    charts.headline(
        f"In {county}, {top5.iloc[0]['vendor_name']} leads vendors with "
        f"{charts.short(top5.iloc[0]['revenue'], money=True)}"
    )
    # "All available data" has no prior year: those tiles then have no comparison.
    prior_share = tiles["prior_top5_share"]
    change = tiles["vendor_change_pct"]
    charts.kpi_row([
        {"label": "Top vendor revenue", "value": tiles["top_vendor_revenue"], "kind": "money",
         "delta": tiles["top_vendor_revenue"] - tiles["top5_avg_revenue"],
         "versus": "vs 5-vendor average", "neutral": True},
        {"label": "Top 5 share of county revenue", "value": tiles["top5_share"], "kind": "percent",
         "delta": tiles["top5_share"] - prior_share if prior_share is not None else None,
         "versus": f"vs {charts.fmt(prior_share, 'percent')} prior year" if prior_share is not None else None},
        {"label": f"{vendor} revenue in {county}", "value": tiles["vendor_revenue"], "kind": "money",
         "delta": tiles["vendor_revenue"] - tiles["prior_vendor_revenue"] if change is not None else None,
         # The dollar change alone hides how big it is; give the percent too.
         "versus": f"({change:+.1%}) vs prior year" if change is not None else None},
        {"label": f"Top category: {cat['top_category_name']}",
         "value": cat["top_category_share"], "kind": "percent",
         "delta": cat["top_category_share"] - cat["average_category_share"],
         "versus": f"vs {charts.fmt(cat['average_category_share'], 'percent')} average category",
         "neutral": True},
    ])

    charts.headline(
        f"Five vendors earn {charts.short(top5['revenue'].sum(), money=True)} in {county}",
        selection_note("Revenue (net of returns)", PERIOD, county),
    )
    st.markdown("**Which 5 vendors have the highest revenue in each county?**")
    charts.show(charts.ranked_bar(top5, "vendor_name", "revenue", kind="money", top=5))

    shares = load_category_store_shares(PERIOD, county_name, vendor_number)
    if shares.empty:
        charts.nothing_to_show()
        return
    stores = category_stores(shares, category_code)
    category = stores.iloc[0]["category_name"]
    owner = f"{vendor}'" if vendor.upper().endswith("S") else f"{vendor}'s"
    lead = stores.head(3)
    count = {1: "One store takes", 2: "Two stores take", 3: "Three stores take"}[len(lead)]
    charts.headline(
        f"{count} {charts.fmt(lead['share'].sum(), 'percent')} of {owner} {category} in {county}",
        selection_note(f"Share of {owner} {category} revenue (net of returns); "
                       f"the table lists every store that bought it, with exact values", PERIOD, county),
    )
    st.markdown(
        "**For each vendor, what share of its revenue in each category goes to each store?**"
    )
    names, parts = lead["store_name"].tolist(), lead["share"].astype(float).tolist()
    charts.show(charts.waffle([*names, "Every other store"], [*parts, max(1 - sum(parts), 0)]),
                width="content")
    st.caption("Each square = 1% of revenue")
    charts.show(charts.ranked_bar(stores, "store_name", "share", kind="percent",
                                    key="store_no", key_word="store",
                                    lead_colors=[charts.ACCENT, charts.ACCENT_MID, charts.ACCENT_LIGHT][:len(lead)]))
    charts.table(
        stores[["store_name", "share", "store_revenue"]].rename(columns={
            "store_name": "Store", "share": "Share", "store_revenue": "Revenue ($)",
        }),
        {"Share": "percent", "Revenue ($)": "money"},
    )


def size_label(size_ml) -> str:
    """A bottle size as it reads on the chart: 750 mL, 1000 mL, 1.5 mL."""
    return f"{float(size_ml):g} mL"


MINI_ML = 200  # a "mini" is a bottle of 200 mL or less


def sizes_in_order(sizes: pd.DataFrame, county: str) -> None:
    """Screen 3: units by bottle size from smallest to largest, with the minis added up."""
    data = sizes.assign(ml=sizes["bottle_volume_ml"].astype(float), units=sizes["units"].astype(float))
    best = data.loc[data["units"].idxmax()]
    top = size_label(best["ml"])
    minis_total = data.loc[data["ml"] <= MINI_ML, "units"].sum()
    others = data.loc[data["ml"] != best["ml"], "units"]
    if best["ml"] > MINI_ML and minis_total > best["units"]:
        title = f"{top} is the top size, but minis together outsell it"
    elif best["ml"] > MINI_ML and minis_total >= 0.8 * best["units"]:
        title = f"{top} is the top size, but minis together nearly match it"
    elif not others.empty and others.max() > 0:
        title = f"{top} outsells every other size, {best['units'] / others.max():.1f}x the next best seller"
    else:
        title = f"{top} is the only size sold in {county}"

    big_enough = data["units"] >= 0.01 * data["units"].sum()
    shown, left_out = data[big_enough].sort_values("ml"), data[~big_enough].sort_values("ml")
    charts.headline(title, selection_note("Units (bottles, net of returns), smallest bottle to largest",
                                          PERIOD, county))
    charts.show(charts.size_columns(
        shown["ml"].map(size_label).tolist(), shown["units"].tolist(), top,
        int((shown["ml"] <= MINI_ML).sum()), minis_total))
    note = f"Minis are bottles of {MINI_ML} mL or less."
    if not left_out.empty:
        note += f" Not shown, under 1% of units each: {', '.join(left_out['ml'].map(size_label))}."
    st.caption(note)


def bottle_sizes():
    st.title("Bottle sizes")
    county_name = county_picker("bottle-sizes")
    if county_name is None:
        st.info("Choose a county in the sidebar to see its bottle sizes.")
        return
    county = county_name.title()
    sizes = load_bottle_sizes(PERIOD, county_name)
    if sizes.empty:
        charts.nothing_to_show()
        return

    tiles = load_bottle_size_tiles(PERIOD, county_name).iloc[0]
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
         "delta": tiles["lead_units"] if has_second else None, "versus": "vs 2nd place",
         "neutral": True},
        {"label": "Top size share of units", "value": tiles["top_share"], "kind": "percent",
         "delta": tiles["top_share"] - prior_share if has_prior else None,
         # The change is often a fraction of a point, so name last year's share too.
         "versus": f"vs {charts.fmt(prior_share, 'percent')} prior year" if has_prior else None},
        *([{"label": f"Top size lead over 2nd place ({second})",
            "value": tiles["lead_units"], "kind": "count"}] if has_second else []),
    ])

    # "Twice any other size" is only true when the top size sells at least double the runner-up.
    if has_second and tiles["top_units"] >= 2 * tiles["second_units"]:
        sells = f"{top} sells {charts.short(tiles['top_units'])} bottles, twice any other size"
    else:
        lead = f", {charts.short(tiles['lead_units'])} more than {second}" if has_second else ""
        sells = f"{top} sells {charts.short(tiles['top_units'])} bottles in {county}{lead}"
    charts.headline(
        sells,
        selection_note("Units (bottles, net of returns)", PERIOD, county),
    )
    st.markdown("**Which bottle size (mL) sells the most units in each county?**")
    charts.show(charts.ranked_bar(
        sizes.assign(size=sizes["bottle_volume_ml"].map(size_label)), "size", "units", kind="count",
    ))
    sizes_in_order(sizes, county)


def count_word(n: int) -> str:
    """A small count as a headline opens with it: 10 becomes "Ten"."""
    words = ["No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten"]
    return words[n] if n < len(words) else f"{n:,}"


def chain_name(store_name: str) -> str:
    """The chain part of a store's name: "HY-VEE FAST AND FRESH/ALTOONA" gives "Hy-Vee Fast & Fresh"."""
    chain = re.split(r"/|#|\(|\s-\s|\d", store_name.upper())[0]
    return charts.display_name(re.sub(r"\s+AND\s+", " & ", chain).strip())


def growth_balance(change: dict, quarter: str, previous: str, where: str) -> None:
    """Screen 4: dollars added by every ranked store that grew, against dollars lost by the rest."""
    gained, lost = change["eligible_gained"], change["eligible_lost"]
    if not gained and not lost:
        return
    net = gained - lost
    if abs(net) < 0.02 * max(gained, lost):
        title = f"{quarter} was a wash: growers and shrinkers nearly cancel out"
    elif net > 0:
        title = f"Growers outpaced shrinkers by {charts.short(net, money=True)} in {quarter}"
    else:
        title = f"Shrinkers outweighed growers by {charts.short(-net, money=True)} in {quarter}"
    charts.headline(title, (
        f"Revenue (net of returns) $ change, {quarter} vs {previous}, {where}; all "
        f"{charts.fmt(change['eligible_stores'], 'count')} ranked stores "
        f"({charts.fmt(metrics.MIN_PREVIOUS_QUARTER_REVENUE, 'money')}+ in {previous} and still buying in {quarter})"))
    sign = "+" if net > 0 else ""
    charts.show(charts.balance(lost, gained, (
        f"Net change: <b>{sign}{charts.short(net, money=True)} "
        f"({charts.fmt(net / change['eligible_previous'], 'change')})</b>")))


def steepest_drops(shrinkers: pd.DataFrame, quarter: str, previous: str, note: str) -> None:
    """Screen 4: the listed shrinkers by dollars lost, and who to call about it."""
    drops = shrinkers.assign(lost=-shrinkers["dollar_change"]).sort_values("lost", ascending=False)
    first = drops.iloc[0]
    title = f"{first['store_name']} lost {charts.short(first['lost'], money=True)}"
    advice = f"Add {first['store_name']} to the call list; it lost the most dollars of the stores on this list."

    chains = drops["store_name"].map(chain_name)
    chain, size = chains.value_counts().index[0], int(chains.value_counts().iloc[0])
    if size >= 3:
        combined = drops.loc[chains == chain, "lost"].sum()
        number = count_word(size).lower()
        group = f"all {number} {chain} stores"
        times = first["lost"] / combined
        if chain_name(first["store_name"]) == chain or times <= 1:
            title += f"; {group} here lost {charts.short(combined, money=True)} combined"
        elif times >= 1.75:
            much = "twice" if round(times) == 2 else f"{times:.0f} times"
            title += f", about {much} what {group} here lost combined"
        else:
            title += f", more than {group} here lost combined"
        advice += f" The {number} {chain} drops may be one decision by the chain, so ask about them in one call."
    charts.headline(title, note)
    charts.loss_table(drops, previous, quarter)
    charts.so_what(advice)


def growth():
    st.title("Growth and shrinkage")
    quarter = quarter_picker("growth")
    county = county_filter("growth")
    change = load_quarterly_change(PERIOD, quarter, county)
    growers, shrinkers = change["growers"], change["shrinkers"]
    where = county.title() if county else "all counties"
    # The first quarter of the data has no quarter before it, so no store is eligible.
    if change["eligible_stores"] == 0:
        charts.nothing_to_show(f"{quarter} in {where}")
        return

    previous = metrics.previous_quarter_label(quarter)
    # Dollars first: the biggest percent changes are often small stores.
    charts.headline(f"In {quarter}, shrinking stores lost {charts.short(change['eligible_lost'], money=True)} "
                    f"and growing stores added {charts.short(change['eligible_gained'], money=True)}")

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
    everyone = f"all {where} stores" if county else "all Iowa stores"
    tiles.append({"label": "Net $ change, listed stores", "value": change["net_dollar_change"],
                  "kind": "money",
                  "note": f"{charts.fmt(change['net_pct_change'], 'change')}; {everyone} "
                          f"{charts.fmt(change['all_stores_pct_change'], 'change')} vs {previous}"})
    charts.kpi_row(tiles)

    growth_balance(change, quarter, previous, where)

    note = quarter_note(quarter, previous, where)
    sections = (
        (growers, "grew", "Which 10 stores grew the most?", {"color": charts.ACCENT}),
        (shrinkers, "shrank", "Which 10 stores shrank the most?",
         {"color": charts.NEGATIVE, "smallest": True}),
    )
    for stores, verb, question, style in sections:
        if stores.empty:
            charts.nothing_to_show(f"stores that {verb} in {quarter}, {where}")
            continue
        top = charts.fmt(abs(stores.iloc[0]["pct_change"]), "percent")
        section_note = note
        if verb == "shrank":
            section_note += (
                ". Some of these stores reopened under a new store number (for example Hy-Vee "
                "Fast and Fresh stores now trading as Pump & Pantry), so part of the drop is a "
                "change of name, not lost sales")
        charts.headline(f"{count_word(len(stores))} stores {verb} by up to {top} in {quarter}",
                        section_note)
        st.markdown(f"**{question}**")
        charts.show(charts.ranked_bar(stores, "store_name", "pct_change", kind="change",
                                        key="store_no", key_word="store", **style))
    if not shrinkers.empty:
        steepest_drops(shrinkers, quarter, previous, note)

    # "Listed" keeps these totals apart from the balance chart's, which cover every ranked store.
    gained, lost = growers["dollar_change"].sum(), shrinkers["dollar_change"].sum()
    charts.headline(
        f"The listed growers added {charts.fmt(gained, 'money')}, the listed shrinkers lost {charts.fmt(-lost, 'money')}",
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


COVER = st.Page(cover, title="Cover", url_path="cover", default=True)
BEST_BUYERS = st.Page(best_buyers, title="1. Best buyers", url_path="best-buyers")
page = st.navigation([
    COVER,
    BEST_BUYERS,
    st.Page(vendors, title="2. Vendors", url_path="vendors"),
    st.Page(bottle_sizes, title="3. Bottle sizes", url_path="bottle-sizes"),
    st.Page(growth, title="4. Growth and shrinkage", url_path="growth"),
])
if page != COVER:
    PERIOD = period_filter()
page.run()
