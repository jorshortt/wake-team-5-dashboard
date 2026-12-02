"""Mockup of the four screens drawn in design.md. Run it with:  streamlit run mockup.py

Every number here is made up (a few names and totals echo spec.md). The mockup
never connects to the database. Every headline, tile, and chart goes through
dashboard/charts.py, so the house style is the real one.
"""

import pandas as pd
import streamlit as st

from dashboard import charts

st.set_page_config(page_title="Prairie States Spirits (mockup)", layout="wide")

# ---- Made-up data -----------------------------------------------------------

STORES_REVENUE = pd.DataFrame(
    {
        "Store": [
            "HY-VEE #3 / BDI / DES MOINES",
            "CENTRAL CITY 2",
            "ANOTHER ROUND / DEWITT",
            "SAM'S CLUB 8162 / CEDAR RAPIDS",
            "HY-VEE WINE AND SPIRITS #1 (1281) / IOWA CITY",
            "FAREWAY STORES #872 / ANKENY",
            "CASEY'S GENERAL STORE #2893 / ALTOONA",
            "TARGET STORE T-1859 / WEST DES MOINES",
            "KUM & GO #402 / CEDAR FALLS",
            "WALMART 1501 / DAVENPORT",
        ],
        "Revenue": [13435463, 12993440, 6319475, 5410220, 5102880, 4388010, 4102450, 3894120, 3650770, 3511900],
    }
)
STORES_UNITS = pd.DataFrame(
    {
        "Store": [
            "HY-VEE #3 / BDI / DES MOINES",
            "CENTRAL CITY 2",
            "HY-VEE WINE AND SPIRITS #1 (1281) / IOWA CITY",
            "ANOTHER ROUND / DEWITT",
            "SAM'S CLUB 8162 / CEDAR RAPIDS",
            "FAREWAY STORES #872 / ANKENY",
            "CASEY'S GENERAL STORE #2893 / ALTOONA",
            "WALMART 1501 / DAVENPORT",
            "KUM & GO #402 / CEDAR FALLS",
            "TARGET STORE T-1859 / WEST DES MOINES",
        ],
        "Units": [695287, 656620, 388164, 340210, 301850, 262400, 251730, 238900, 226115, 214070],
    }
)

COUNTIES = ["Polk", "Linn", "Scott", "Johnson", "Black Hawk", "Woodbury"]

VENDORS = pd.DataFrame(
    {
        "Vendor": [
            "DIAGEO AMERICAS",
            "SAZERAC COMPANY INC",
            "FIFTH GENERATION DISTILLED SPIRITS, INC.",
            "PERNOD RICARD USA",
            "JIM BEAM BRANDS",
        ],
        "Revenue": [19789950, 16271591, 7384110, 6516937, 6146462],
    }
)
CATEGORIES = ["CANADIAN WHISKIES", "AMERICAN VODKAS", "STRAIGHT BOURBON WHISKIES", "TEQUILA"]
CATEGORY_SHARES = pd.DataFrame(
    {
        "Store": [
            "HY-VEE #3 / BDI / DES MOINES",
            "CENTRAL CITY 2",
            "HY-VEE FOOD STORE / URBANDALE",
            "FAREWAY STORES #872 / ANKENY",
            "CASEY'S GENERAL STORE #2893 / ALTOONA",
            "TARGET STORE T-1859 / WEST DES MOINES",
            "All other Polk stores",
        ],
        "Share": [0.1976, 0.1323, 0.0536, 0.0488, 0.0412, 0.0377, 0.4888],
    }
)
CATEGORY_SHARES["Revenue"] = (CATEGORY_SHARES["Share"] * 5203003).round()

SIZES = pd.DataFrame(
    {
        "Bottle size": ["750 mL", "1000 mL", "100 mL", "375 mL", "1750 mL", "50 mL", "200 mL", "1500 mL"],
        "Units": [2153874, 1049799, 985258, 610420, 402115, 211380, 98760, 41200],
    }
)

QUARTERS_LATEST = ["Q4 2025", "Q1 2026", "Q2 2026", "Q3 2026"]
QUARTERS_ALL = [f"Q{q} {y}" for y in range(2023, 2027) for q in range(1, 5)][:-1]

GROWERS = pd.DataFrame(
    {
        "Store": [
            "NEWTON QUICKSTOP / NEWTON",
            "LUCKY'S MARKET / OSKALOOSA",
            "BIG RIVER LIQUOR / BURLINGTON",
            "CORNER PANTRY / ATLANTIC",
            "PRAIRIE WINE & SPIRITS / AMES",
            "HOMETOWN FOODS / MARSHALLTOWN",
            "LAKESIDE MART / CLEAR LAKE",
            "VALLEY STOP / DECORAH",
            "TWO RIVERS CASH SAVER / CLINTON",
            "DOWNTOWN LIQUORS / DUBUQUE",
        ],
        "Previous": [5287, 6120, 7010, 5890, 9400, 8120, 6540, 7770, 12100, 10450],
        "Current": [33799, 24950, 25820, 20440, 29080, 22510, 17900, 20150, 29800, 23720],
    }
)
GROWERS["Dollar change"] = GROWERS["Current"] - GROWERS["Previous"]
GROWERS["Change"] = GROWERS["Dollar change"] / GROWERS["Previous"]
SHRINKERS = pd.DataFrame(
    {
        "Store": [
            "HY-VEE FAST AND FRESH #5 (7584) / URBANDALE",
            "OLD TOWN SPIRITS / COUNCIL BLUFFS",
            "MAIN STREET CONVENIENCE / MASON CITY",
            "RIVERVIEW LIQUOR / SIOUX CITY",
            "EAST SIDE MARKET / DES MOINES",
            "NORTHGATE FOODS / WATERLOO",
            "CROSSROADS QUICK STOP / FORT DODGE",
            "SUNSET WINE CELLAR / WEST BURLINGTON",
            "COUNTY LINE LIQUOR / OTTUMWA",
            "GRAND AVENUE MART / SPENCER",
        ],
        "Previous": [20536, 14900, 12480, 16050, 11300, 13720, 9860, 10940, 8650, 9210],
        "Current": [125, 330, 410, 650, 520, 780, 600, 890, 710, 940],
    }
)
SHRINKERS["Dollar change"] = SHRINKERS["Current"] - SHRINKERS["Previous"]
SHRINKERS["Change"] = SHRINKERS["Dollar change"] / SHRINKERS["Previous"]


# ---- Sidebar ----------------------------------------------------------------

screen = st.sidebar.radio(
    "Screen",
    ["1. Best buyers", "2. Vendors and category shares", "3. Bottle sizes", "4. Growth and shrinkage"],
)
period = st.sidebar.radio("Time period", ["Latest year", "All available data"])
period_note = "Oct 2025 to Sep 2026" if period == "Latest year" else "Jan 2023 to Sep 2026"


def county_filter(required: bool) -> str:
    """Screens 2 and 3 need one county; Screens 1 and 4 can take all."""
    options = COUNTIES if required else ["All counties"] + COUNTIES
    return st.sidebar.selectbox("County", options, index=0)


# ---- Screen 1 ---------------------------------------------------------------

if screen.startswith("1"):
    county = county_filter(required=False)
    st.warning("Mockup: made-up numbers")
    st.title("HY-VEE #3 / BDI / DES MOINES is our best buyer at $13.4M")
    top = STORES_REVENUE.iloc[0]["Revenue"]
    top10 = STORES_REVENUE["Revenue"].sum()
    charts.kpi_row(
        [
            {"label": "Top store revenue", "value": top, "kind": "money", "delta": top - top10 / 10, "versus": "vs top-10 average"},
            {"label": "Top 10 share of revenue", "value": 0.312, "kind": "percent", "delta": 0.014, "versus": "vs prior year"},
            {"label": "Stores in selection", "value": 2613, "kind": "count", "delta": -41, "versus": "vs prior year"},
        ]
    )
    scope = county if county != "All counties" else "all counties"
    charts.headline(
        f"Ten stores bought {charts.fmt(top10, 'money')} of our revenue",
        f"Revenue (net of returns), {period_note}, {scope}",
    )
    charts.show(charts.ranked_bar(STORES_REVENUE, "Store", "Revenue", "money"))
    units10 = STORES_UNITS["Units"].sum()
    charts.headline(
        f"The top 10 stores bought {charts.fmt(units10, 'count')} bottles",
        f"Units (bottles, net of returns), {period_note}, {scope}",
    )
    charts.show(charts.ranked_bar(STORES_UNITS, "Store", "Units", "count"))

# ---- Screen 2 ---------------------------------------------------------------

elif screen.startswith("2"):
    county = county_filter(required=True)
    vendor = st.sidebar.selectbox("Vendor", VENDORS["Vendor"], index=0)
    category = st.sidebar.selectbox("Category", CATEGORIES, index=0)
    st.warning("Mockup: made-up numbers")
    st.title(f"In {county}, DIAGEO AMERICAS leads vendors with $19.8M")
    top5 = VENDORS["Revenue"].sum()
    charts.kpi_row(
        [
            {"label": "Top vendor revenue", "value": 19789950, "kind": "money", "delta": 19789950 - top5 / 5, "versus": "vs 5-vendor average"},
            {"label": "Top 5 share of county revenue", "value": 0.47, "kind": "percent", "delta": 0.02, "versus": "vs prior year"},
            {"label": "Vendor revenue in county", "value": 19789950, "kind": "money", "delta": 1204000, "versus": "vs prior year"},
        ]
    )
    charts.headline(
        f"Five vendors earn {charts.fmt(top5, 'money')} in {county}",
        f"Revenue (net of returns), {period_note}, {county}",
    )
    charts.show(charts.ranked_bar(VENDORS, "Vendor", "Revenue", "money", top=5))
    charts.headline(
        f"Three stores take 38.4% of {vendor}'s {category.title()} in {county}",
        f"Share of the vendor's category revenue in {county}, {period_note}",
    )
    charts.show(
        charts.ranked_bar(
            CATEGORY_SHARES, "Store", "Share", "percent",
            highlight=CATEGORY_SHARES.iloc[0]["Store"], top=7,
        )
    )
    table = CATEGORY_SHARES.assign(
        Share=CATEGORY_SHARES["Share"].map(lambda v: charts.fmt(v, "percent")),
        Revenue=CATEGORY_SHARES["Revenue"].map(lambda v: charts.fmt(v, "money")),
    )
    st.dataframe(table, hide_index=True, width="stretch")

# ---- Screen 3 ---------------------------------------------------------------

elif screen.startswith("3"):
    county = county_filter(required=True)
    st.warning("Mockup: made-up numbers")
    st.title(f"750 mL is the best-selling bottle size in {county}")
    total = SIZES["Units"].sum()
    first, second = SIZES.iloc[0]["Units"], SIZES.iloc[1]["Units"]
    charts.kpi_row(
        [
            {"label": "Top size units", "value": first, "kind": "count", "delta": first - second, "versus": "vs 2nd place"},
            {"label": "Top size share of units", "value": first / total, "kind": "percent", "delta": 0.011, "versus": "vs prior year"},
            {"label": "Lead over 2nd place", "value": first - second, "kind": "count", "delta": 31200, "versus": "vs prior year"},
        ]
    )
    charts.headline(
        f"750 mL sells {first / 1e6:.1f}M bottles, twice any other size",
        f"Units (bottles), {period_note}, {county}",
    )
    charts.show(charts.ranked_bar(SIZES, "Bottle size", "Units", "count", top=8))

# ---- Screen 4 ---------------------------------------------------------------

else:
    quarters = QUARTERS_LATEST if period == "Latest year" else QUARTERS_ALL
    quarter = st.sidebar.selectbox("Quarter", quarters, index=len(quarters) - 1)
    county = county_filter(required=False)
    st.warning("Mockup: made-up numbers")
    st.title(f"Newton Quickstop grew most in {quarter}; Hy-Vee Fast and Fresh #5 fell most")
    charts.kpi_row(
        [
            {"label": "Stores ranked", "value": 1892, "kind": "count", "delta": 1892 - 2613, "versus": "vs all stores"},
            {"label": "Top grower % change", "value": GROWERS.iloc[0]["Change"], "kind": "percent", "delta": 1.12, "versus": "vs prior quarter"},
            {"label": "Top shrinker % change", "value": SHRINKERS.iloc[0]["Change"], "kind": "percent", "delta": -0.08, "versus": "vs prior quarter"},
        ]
    )
    scope = county if county != "All counties" else "all counties"
    note = f"Revenue % change vs the previous quarter, {scope}; stores with $5,000+ in the previous quarter"
    charts.headline(f"Ten stores grew by up to {charts.fmt(GROWERS.iloc[0]['Change'], 'percent')} in {quarter}", note)
    charts.show(charts.ranked_bar(GROWERS, "Store", "Change", "percent"))

    charts.headline(f"Ten stores shrank by up to {charts.fmt(abs(SHRINKERS.iloc[0]['Change']), 'percent')} in {quarter}", note)
    shrink = SHRINKERS.assign(Decline=SHRINKERS["Change"].abs())
    fig = charts.ranked_bar(shrink, "Store", "Decline", "percent")
    fig.update_traces(marker_color=charts.NEGATIVE, texttemplate="-%{x:.1%}")
    charts.show(fig)

    gained = GROWERS["Dollar change"].sum()
    lost = -SHRINKERS["Dollar change"].sum()
    charts.headline(
        f"Growers added {charts.fmt(gained, 'money')}, shrinkers lost {charts.fmt(lost, 'money')}",
        f"Dollar change vs the previous quarter, {quarter}",
    )
    both = pd.concat([GROWERS, SHRINKERS])[["Store", "Previous", "Current", "Change", "Dollar change"]]
    both = both.assign(
        Previous=both["Previous"].map(lambda v: charts.fmt(v, "money")),
        Current=both["Current"].map(lambda v: charts.fmt(v, "money")),
        Change=both["Change"].map(lambda v: ("+" if v >= 0 else "-") + charts.fmt(abs(v), "percent")),
        **{"Dollar change": both["Dollar change"].map(lambda v: ("+" if v >= 0 else "-") + charts.fmt(abs(v), "money"))},
    )
    st.dataframe(both, hide_index=True, width="stretch")
