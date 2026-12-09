"""The data layer: one function for each figure the dashboard shows.

Each function takes the database engine and returns a small DataFrame. The
heavy work (joining, filtering, adding up) happens in SQL on the server, so
only the finished numbers travel to the app. Queries on the course server
stop after 30 seconds; aggregating in SQL keeps them well under that.

The screens in streamlit_app.py call these functions; the tests in tests/
call the same functions and check their answers against the database.

Add one function here for each figure your spec defines.
"""

from datetime import date

import pandas as pd
import sqlalchemy
from sqlalchemy import text


def read_sql(engine: sqlalchemy.Engine, sql: str, params: dict | None = None) -> pd.DataFrame:
    """Run one read-only query and hand back the rows.

    Values from filters go in `params` (written `:name` in the SQL), never
    pasted into the SQL text.
    """
    with engine.connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


def about(engine: sqlalchemy.Engine) -> pd.DataFrame:
    """What this database is, in one row. Every course database has it."""
    return read_sql(engine, "SELECT display_name, description, granularity FROM meta.about")



# ---------------------------------------------------------------------------
# Time periods (spec: "Time periods"). Every screen uses these two choices.
# October 2026 is a partial quarter, so no period ever reaches into it.
# ---------------------------------------------------------------------------

LATEST_YEAR = "Latest year"
ALL_DATA = "All available data"
PERIODS = [LATEST_YEAR, ALL_DATA]

_PERIOD_BOUNDS = {
    LATEST_YEAR: (date(2025, 10, 1), date(2026, 9, 30)),
    ALL_DATA: (date(2023, 1, 2), date(2026, 9, 30)),
}


def period_bounds(period: str) -> tuple[date, date]:
    """First and last day (both included) of a time period choice."""
    try:
        return _PERIOD_BOUNDS[period]
    except KeyError:
        raise ValueError(f"Unknown period {period!r}; choose one of {PERIODS}") from None


# Net of returns: returns are lines with negative dollars and bottles, and they
# stay in the sums. Lines are never counted by invoice_id (it changes meaning
# in September 2025), so these figures only add up amounts.
_STORE_TOTAL_SQL = """
    SELECT st.store_no, st.store_name, c.county_name,
           SUM({measure}) AS {name}
    FROM sales s
    JOIN store st ON st.store_no = s.store_no
    JOIN county c ON c.county_fips = st.county_fips
    WHERE s.ordered_on BETWEEN :start AND :end
      AND (CAST(:county AS text) IS NULL OR c.county_name = :county)
    GROUP BY st.store_no, st.store_name, c.county_name
    ORDER BY {name} DESC, st.store_name
"""


def _store_total(engine, measure: str, name: str, period: str, county: str | None):
    start, end = period_bounds(period)
    sql = _STORE_TOTAL_SQL.format(measure=measure, name=name)
    return read_sql(engine, sql, {"start": start, "end": end, "county": county})


def store_revenue(engine: sqlalchemy.Engine, period: str, county: str | None = None) -> pd.DataFrame:
    """Each store's revenue in dollars (net of returns), highest first.

    Columns: store_no, store_name, county_name, revenue. `county=None` means
    all counties.
    """
    return _store_total(engine, "s.sale_dollars", "revenue", period, county)


def store_units(engine: sqlalchemy.Engine, period: str, county: str | None = None) -> pd.DataFrame:
    """Each store's bottles sold (net of returns), highest first.

    Columns: store_no, store_name, county_name, units. `county=None` means
    all counties.
    """
    return _store_total(engine, "s.bottles_sold", "units", period, county)


def prior_period_bounds(period: str) -> tuple[date, date] | None:
    """The same four quarters one year earlier, or None when there is no prior year.

    "Latest year" compares with 2024-10-01 to 2025-09-30. "All available data"
    has no prior year, so its "vs prior year" tiles show "n/a".
    """
    if period == LATEST_YEAR:
        return (date(2024, 10, 1), date(2025, 9, 30))
    if period == ALL_DATA:
        return None
    raise ValueError(f"Unknown period {period!r}; choose one of {PERIODS}")


def prior_store_revenue(engine: sqlalchemy.Engine, period: str, county: str | None = None) -> pd.DataFrame:
    """Each store's revenue in the same 12 months one year earlier, highest first.

    Same columns as `store_revenue`; no rows for "All available data", which has
    no prior year.
    """
    prior = prior_period_bounds(period)
    if prior is None:
        return pd.DataFrame(columns=["store_no", "store_name", "county_name", "revenue"])
    sql = _STORE_TOTAL_SQL.format(measure="s.sale_dollars", name="revenue")
    return read_sql(engine, sql, {"start": prior[0], "end": prior[1], "county": county})


def top10_declines(engine: sqlalchemy.Engine, period: str) -> pd.DataFrame:
    """How many of the period's top 10 stores by revenue bought less than a year earlier, and by how much.

    One row: stores, dollars_lost (added up over those stores only). A store with
    no sales the year before has nothing to fall from, so it is not counted.
    """
    prior = prior_store_revenue(engine, period).set_index("store_no")["revenue"].astype(float)
    top10 = store_revenue(engine, period).head(10)
    lost = top10["store_no"].map(prior).astype(float) - top10["revenue"].astype(float)
    lost = lost[lost > 0]
    return pd.DataFrame([{"stores": len(lost), "dollars_lost": lost.sum()}])


# One row per store for a date range; the top-10 pieces are added up from it.
_TILE_SQL = """
    WITH per_store AS (
        SELECT s.store_no,
               SUM(s.sale_dollars) AS revenue,
               SUM(s.bottles_sold) AS units
        FROM sales s
        JOIN store st ON st.store_no = s.store_no
        JOIN county c ON c.county_fips = st.county_fips
        WHERE s.ordered_on BETWEEN :start AND :end
          AND (CAST(:county AS text) IS NULL OR c.county_name = :county)
        GROUP BY s.store_no
    ), top_rev AS (SELECT revenue FROM per_store ORDER BY revenue DESC LIMIT 10),
       top_units AS (SELECT units FROM per_store ORDER BY units DESC LIMIT 10)
    SELECT (SELECT SUM(revenue) FROM top_rev) AS top10_revenue,
           (SELECT MAX(revenue) FROM top_rev) AS top_store_revenue,
           (SELECT SUM(revenue) FROM per_store) AS total_revenue,
           (SELECT COUNT(*) FROM per_store) AS stores_in_selection,
           (SELECT COUNT(*) FROM store st
            LEFT JOIN county c ON c.county_fips = st.county_fips
            WHERE CAST(:county AS text) IS NULL OR c.county_name = :county) AS all_stores,
           (SELECT AVG(units) FROM top_units) AS top10_avg_units,
           (SELECT MAX(units) FROM top_units) AS top_store_units
"""


def store_tiles(engine: sqlalchemy.Engine, period: str, county: str | None = None) -> pd.DataFrame:
    """The Screen 1 tile figures in one row, net of returns.

    Columns: top10_avg_revenue, top_store_revenue, top10_revenue, total_revenue,
    top10_share, stores_in_selection, all_stores, top10_avg_units, top_store_units, and the
    prior-year pieces prior_top10_revenue, prior_total_revenue, prior_top10_share.
    The prior-year columns are empty (n/a) for "All available data". The prior
    year uses its own top 10 stores. `county=None` means all counties.
    """
    start, end = period_bounds(period)
    cur = read_sql(engine, _TILE_SQL, {"start": start, "end": end, "county": county}).iloc[0]

    top10 = cur["top10_revenue"]
    total = cur["total_revenue"]
    out = {
        "top10_avg_revenue": top10 / 10 if pd.notna(top10) else None,
        "top_store_revenue": cur["top_store_revenue"],
        "top10_revenue": top10,
        "total_revenue": total,
        "top10_share": top10 / total if pd.notna(top10) and total else None,
        "stores_in_selection": cur["stores_in_selection"],
        "all_stores": cur["all_stores"],
        "top10_avg_units": cur["top10_avg_units"],
        "top_store_units": cur["top_store_units"],
        "prior_top10_revenue": None,
        "prior_total_revenue": None,
        "prior_top10_share": None,
    }
    prior = prior_period_bounds(period)
    if prior is not None:
        p = read_sql(engine, _TILE_SQL, {"start": prior[0], "end": prior[1], "county": county}).iloc[0]
        out["prior_top10_revenue"] = p["top10_revenue"]
        out["prior_total_revenue"] = p["total_revenue"]
        if pd.notna(p["top10_revenue"]) and p["total_revenue"]:
            out["prior_top10_share"] = p["top10_revenue"] / p["total_revenue"]
    return pd.DataFrame([out])


# ---------------------------------------------------------------------------
# Screen 2: vendors in a county (Issue #14). A county is always required; the
# vendor comes from the sales line itself, not from the item table.
# ---------------------------------------------------------------------------

# Revenue per vendor in one county for a date range, net of returns. A `limit`
# of NULL means every vendor.
_VENDOR_REVENUE_SQL = """
    SELECT s.vendor_number, v.vendor_name, SUM(s.sale_dollars) AS revenue
    FROM sales s
    JOIN vendor v ON v.vendor_number = s.vendor_number
    JOIN store st ON st.store_no = s.store_no
    JOIN county c ON c.county_fips = st.county_fips
    WHERE s.ordered_on BETWEEN :start AND :end
      AND c.county_name = :county
    GROUP BY s.vendor_number, v.vendor_name
    ORDER BY revenue DESC, v.vendor_name
    LIMIT :limit
"""


def _county_vendors(engine, start: date, end: date, county: str, limit: int | None = None):
    params = {"start": start, "end": end, "county": county, "limit": limit}
    return read_sql(engine, _VENDOR_REVENUE_SQL, params)


def top_vendors(
    engine: sqlalchemy.Engine, period: str, county: str, limit: int = 5
) -> pd.DataFrame:
    """The highest-revenue vendors in one county, net of returns, highest first.

    Columns: vendor_number, vendor_name, revenue. `county` is required (there
    is no all-counties view). `limit` defaults to the top 5.
    """
    start, end = period_bounds(period)
    return _county_vendors(engine, start, end, county, limit)


def _vendor_year(vendors: pd.DataFrame, vendor_number: str | None) -> dict:
    """Top-5 pieces and one vendor's revenue from a county's vendor list."""
    top5 = vendors.head(5)["revenue"]
    total = vendors["revenue"].sum()
    chosen = vendor_number if vendor_number is not None else (
        str(vendors.iloc[0]["vendor_number"]) if len(vendors) else None
    )
    row = vendors[vendors["vendor_number"].astype(str) == chosen] if chosen else vendors.iloc[0:0]
    return {
        "top5_revenue": top5.sum() if len(top5) else None,
        "top5_avg_revenue": top5.mean() if len(top5) else None,
        "county_revenue": total if len(vendors) else None,
        "top_vendor_revenue": top5.iloc[0] if len(top5) else None,
        "vendor_number": chosen,
        "vendor_name": row.iloc[0]["vendor_name"] if len(row) else None,
        "vendor_revenue": row.iloc[0]["revenue"] if len(row) else 0.0,
    }


def vendor_tiles(
    engine: sqlalchemy.Engine,
    period: str,
    county: str,
    vendor_number: str | None = None,
) -> pd.DataFrame:
    """The Screen 2 tile figures in one row, net of returns.

    Columns: top5_avg_revenue, top_vendor_revenue, top5_revenue,
    county_revenue, top5_share, vendor_number, vendor_name, vendor_revenue,
    prior_top5_revenue, prior_county_revenue, prior_top5_share,
    prior_vendor_revenue, vendor_change_pct (a fraction, so -0.023 is -2.3%).
    `vendor_number=None` means the county's top vendor. The prior-year columns
    are empty (n/a) for "All available data"; the prior year uses its own
    top 5 vendors.
    """
    if vendor_number is not None:
        vendor_number = str(vendor_number)  # the database keeps vendor numbers as text
    start, end = period_bounds(period)
    cur = _vendor_year(_county_vendors(engine, start, end, county), vendor_number)

    out = {
        "top5_avg_revenue": cur["top5_avg_revenue"],
        "top_vendor_revenue": cur["top_vendor_revenue"],
        "top5_revenue": cur["top5_revenue"],
        "county_revenue": cur["county_revenue"],
        "top5_share": cur["top5_revenue"] / cur["county_revenue"] if cur["county_revenue"] else None,
        "vendor_number": cur["vendor_number"],
        "vendor_name": cur["vendor_name"],
        "vendor_revenue": cur["vendor_revenue"],
        "prior_top5_revenue": None,
        "prior_county_revenue": None,
        "prior_top5_share": None,
        "prior_vendor_revenue": None,
        "vendor_change_pct": None,
    }
    prior = prior_period_bounds(period)
    if prior is not None:
        old = _vendor_year(_county_vendors(engine, prior[0], prior[1], county), cur["vendor_number"])
        out["prior_top5_revenue"] = old["top5_revenue"]
        out["prior_county_revenue"] = old["county_revenue"]
        if old["county_revenue"]:
            out["prior_top5_share"] = old["top5_revenue"] / old["county_revenue"]
        if old["vendor_revenue"]:
            out["prior_vendor_revenue"] = old["vendor_revenue"]
            out["vendor_change_pct"] = (cur["vendor_revenue"] - old["vendor_revenue"]) / old["vendor_revenue"]
    return pd.DataFrame([out])


_BOTTLE_SIZE_SQL = """
    SELECT s.bottle_volume_ml, SUM(s.bottles_sold) AS units
    FROM sales s
    JOIN store st ON st.store_no = s.store_no
    JOIN county c ON c.county_fips = st.county_fips
    WHERE s.ordered_on BETWEEN :start AND :end
      AND c.county_name = :county
    GROUP BY s.bottle_volume_ml
    ORDER BY units DESC, s.bottle_volume_ml
"""


def _county_bottle_sizes(engine, start: date, end: date, county: str) -> pd.DataFrame:
    return read_sql(engine, _BOTTLE_SIZE_SQL, {"start": start, "end": end, "county": county})


def bottle_size_units(engine: sqlalchemy.Engine, period: str, county: str) -> pd.DataFrame:
    """Units sold by bottle size in one county, net of returns, highest first.

    Columns: bottle_volume_ml, units. `county` is required (one county at a
    time). Lines are never counted by invoice_id; units add up bottles_sold.
    """
    start, end = period_bounds(period)
    return _county_bottle_sizes(engine, start, end, county)


def _units_of_size(sizes: pd.DataFrame, size_ml) -> float | None:
    row = sizes[sizes["bottle_volume_ml"] == size_ml]
    return row.iloc[0]["units"] if len(row) else None


def bottle_size_tiles(engine: sqlalchemy.Engine, period: str, county: str) -> pd.DataFrame:
    """The Screen 3 tile figures in one row, net of returns.

    Columns: top_size_ml, top_units, second_size_ml, second_units,
    lead_units (top minus second), county_units, top_share (a fraction, so
    0.317 is 31.7%), prior_top_units, prior_county_units, prior_top_share.
    The prior-year columns are for the same bottle size and are empty (n/a)
    for "All available data", and when that size had no sales the year before.
    A county with only one size has no second place, so its lead is empty too.
    """
    start, end = period_bounds(period)
    sizes = _county_bottle_sizes(engine, start, end, county)
    out = {
        "top_size_ml": None, "top_units": None,
        "second_size_ml": None, "second_units": None, "lead_units": None,
        "county_units": None, "top_share": None,
        "prior_top_units": None, "prior_county_units": None, "prior_top_share": None,
    }
    if len(sizes):
        top = sizes.iloc[0]
        out["top_size_ml"], out["top_units"] = top["bottle_volume_ml"], top["units"]
        out["county_units"] = sizes["units"].sum()
        if out["county_units"]:
            out["top_share"] = top["units"] / out["county_units"]
        if len(sizes) > 1:
            second = sizes.iloc[1]
            out["second_size_ml"], out["second_units"] = second["bottle_volume_ml"], second["units"]
            out["lead_units"] = top["units"] - second["units"]
        prior = prior_period_bounds(period)
        if prior is not None:
            # The prior-year share follows this year's top size, so the two
            # percentages on the tile compare the same bottle size.
            old = _county_bottle_sizes(engine, prior[0], prior[1], county)
            out["prior_county_units"] = old["units"].sum() if len(old) else None
            out["prior_top_units"] = _units_of_size(old, top["bottle_volume_ml"])
            if out["prior_top_units"] is not None and out["prior_county_units"]:
                out["prior_top_share"] = out["prior_top_units"] / out["prior_county_units"]
    return pd.DataFrame([out])


# ---------------------------------------------------------------------------
# Screen 4: quarter-over-quarter store growth and shrinkage (Issue #18).
# Calendar quarters, complete quarters only (October 2026 is never reached).
# Each quarter is compared with the one before it, so Q1 is compared with the
# previous year's Q4. Only stores with at least $5,000 in the previous quarter
# are ranked.
# ---------------------------------------------------------------------------

MIN_PREVIOUS_QUARTER_REVENUE = 5000
_LAST_COMPLETE_QUARTER = (2026, 3)
_FIRST_QUARTER = (2023, 1)


def _quarter_label(year: int, q: int) -> str:
    return f"Q{q} {year}"


def _parse_quarter(label: str) -> tuple[int, int]:
    try:
        q, year = label.split()
        if q[0] != "Q" or not 1 <= int(q[1:]) <= 4:
            raise ValueError
        return int(year), int(q[1:])
    except (ValueError, IndexError):
        raise ValueError(f"Unknown quarter {label!r}; expected a label like 'Q3 2026'") from None


def _shift_quarter(year: int, q: int, by: int) -> tuple[int, int]:
    index = year * 4 + (q - 1) + by
    return index // 4, index % 4 + 1


def quarter_choices(period: str) -> list[str]:
    """The quarters the Screen 4 picker lists, oldest first.

    "Latest year" lists its four quarters (Q4 2025 to Q3 2026); "All available
    data" lists every complete quarter since Q1 2023.
    """
    start, end = period_bounds(period)
    first = (start.year, (start.month - 1) // 3 + 1)
    first = max(first, _FIRST_QUARTER)
    quarters, cur = [], first
    while cur <= _LAST_COMPLETE_QUARTER:
        quarters.append(_quarter_label(*cur))
        cur = _shift_quarter(*cur, 1)
    return quarters


def quarter_bounds(label: str) -> tuple[date, date]:
    """First and last day (both included) of a quarter such as 'Q3 2026'."""
    year, q = _parse_quarter(label)
    first_month = 3 * (q - 1) + 1
    last_month = first_month + 2
    last_day = (date(year + (last_month == 12), last_month % 12 + 1, 1) - pd.Timedelta(days=1)).day
    return date(year, first_month, 1), date(year, last_month, last_day)


def previous_quarter_label(label: str) -> str:
    """The quarter before this one, as a label: 'Q3 2026' gives 'Q2 2026'."""
    return _quarter_label(*_shift_quarter(*_parse_quarter(label), -1))


def previous_quarter_bounds(label: str) -> tuple[date, date]:
    """The quarter before this one (Q1 looks back to the previous year's Q4)."""
    year, q = _parse_quarter(label)
    return quarter_bounds(_quarter_label(*_shift_quarter(year, q, -1)))


# Revenue per store in the selected quarter, the one before, and the one before
# that (only used for the "prior-quarter change" figure), net of returns.
_QUARTERLY_SQL = """
    SELECT st.store_no, st.store_name, c.county_name,
           SUM(s.sale_dollars) FILTER (WHERE s.ordered_on BETWEEN :cur_start AND :cur_end) AS revenue,
           SUM(s.sale_dollars) FILTER (WHERE s.ordered_on BETWEEN :prev_start AND :prev_end) AS previous_revenue,
           SUM(s.sale_dollars) FILTER (WHERE s.ordered_on BETWEEN :old_start AND :old_end) AS older_revenue
    FROM sales s
    JOIN store st ON st.store_no = s.store_no
    JOIN county c ON c.county_fips = st.county_fips
    WHERE s.ordered_on BETWEEN :old_start AND :cur_end
      AND (CAST(:county AS text) IS NULL OR c.county_name = :county)
    GROUP BY st.store_no, st.store_name, c.county_name
"""

_QUARTERLY_COLUMNS = [
    "store_no", "store_name", "county_name", "revenue", "previous_revenue",
    "dollar_change", "pct_change", "prior_quarter_pct_change",
]


def quarterly_change(
    engine: sqlalchemy.Engine, period: str, quarter: str, county: str | None = None
) -> dict:
    """Screen 4: the 10 biggest growers and 10 biggest shrinkers in a quarter.

    Net of returns. `quarter` must be one of `quarter_choices(period)`;
    `county=None` means all counties. Returns a dict with:
      growers, shrinkers: DataFrames (10 rows each, biggest change first) with
        store_no, store_name, county_name, revenue, previous_revenue,
        dollar_change, pct_change (a fraction, so 5.393 is +539.3%) and
        prior_quarter_pct_change (the same store's change in the quarter
        before; empty, shown as n/a, with no revenue the quarter before that);
      eligible_stores: how many stores qualify for ranking;
      eligible_gained, eligible_lost: the dollars added by every ranked store
        that grew, and lost by every one that shrank (both positive);
      eligible_previous: the ranked stores' previous-quarter revenue;
      net_dollar_change: the dollar change of the 20 listed stores added up;
      net_pct_change: net_dollar_change as a fraction of those stores'
        previous-quarter revenue (None with no listed stores);
      all_stores_pct_change: the revenue change of every store in the county
        (or Iowa) from the previous quarter, with no $5,000 rule.
    Only stores with at least $5,000 in the previous quarter and some revenue
    in the selected quarter are ranked; ties are broken by store number.
    """
    if quarter not in quarter_choices(period):
        raise ValueError(f"{quarter!r} is not a quarter of {period!r}: {quarter_choices(period)}")
    cur = quarter_bounds(quarter)
    prev = previous_quarter_bounds(quarter)
    old = previous_quarter_bounds(_quarter_label(*_shift_quarter(*_parse_quarter(quarter), -1)))
    df = read_sql(engine, _QUARTERLY_SQL, {
        "cur_start": cur[0], "cur_end": cur[1],
        "prev_start": prev[0], "prev_end": prev[1],
        "old_start": old[0], "old_end": old[1],
        "county": county,
    })
    for col in ("revenue", "previous_revenue", "older_revenue"):
        df[col] = pd.to_numeric(df[col], errors="coerce")

    eligible = df[(df["previous_revenue"] >= MIN_PREVIOUS_QUARTER_REVENUE) & df["revenue"].notna()].copy()
    eligible["dollar_change"] = eligible["revenue"] - eligible["previous_revenue"]
    eligible["pct_change"] = eligible["dollar_change"] / eligible["previous_revenue"]
    older = eligible["older_revenue"].where(eligible["older_revenue"] > 0)
    eligible["prior_quarter_pct_change"] = (eligible["previous_revenue"] - older) / older

    growers = (eligible[eligible["pct_change"] > 0]
               .sort_values(["pct_change", "store_no"], ascending=[False, True]).head(10))
    shrinkers = (eligible[eligible["pct_change"] < 0]
                 .sort_values(["pct_change", "store_no"], ascending=[True, True]).head(10))
    growers = growers[_QUARTERLY_COLUMNS].reset_index(drop=True)
    shrinkers = shrinkers[_QUARTERLY_COLUMNS].reset_index(drop=True)
    net = float(growers["dollar_change"].sum() + shrinkers["dollar_change"].sum())
    listed_previous = float(growers["previous_revenue"].sum() + shrinkers["previous_revenue"].sum())
    all_previous = float(df["previous_revenue"].sum())
    return {
        "growers": growers,
        "shrinkers": shrinkers,
        "eligible_stores": len(eligible),
        "eligible_gained": float(eligible["dollar_change"].clip(lower=0).sum()),
        "eligible_lost": float(-eligible["dollar_change"].clip(upper=0).sum()),
        "eligible_previous": float(eligible["previous_revenue"].sum()),
        "net_dollar_change": net,
        "net_pct_change": net / listed_previous if listed_previous else None,
        "all_stores_pct_change": (float(df["revenue"].sum()) - all_previous) / all_previous
                                 if all_previous else None,
    }

# Screen 2 follow-up: each store's share of a vendor's categories (Issue #16).
# Categories are grouped by the sales line's category_code; lines with no code
# show as "Uncategorized". Vendor and category come from the sales line itself.
# ---------------------------------------------------------------------------

_CATEGORY_STORE_SQL = """
    WITH per_store AS (
        SELECT s.category_code, s.store_no, SUM(s.sale_dollars) AS store_revenue
        FROM sales s
        JOIN store st ON st.store_no = s.store_no
        JOIN county c ON c.county_fips = st.county_fips
        WHERE s.ordered_on BETWEEN :start AND :end
          AND c.county_name = :county
          AND s.vendor_number = :vendor
        GROUP BY s.category_code, s.store_no
    ), per_category AS (
        SELECT category_code, SUM(store_revenue) AS category_revenue
        FROM per_store
        GROUP BY category_code
    )
    SELECT :vendor AS vendor_number,
           ps.category_code,
           COALESCE(cat.category_name, 'Uncategorized') AS category_name,
           ps.store_no, st.store_name,
           ps.store_revenue,
           pc.category_revenue,
           ps.store_revenue / NULLIF(pc.category_revenue, 0) AS share
    FROM per_store ps
    JOIN per_category pc ON pc.category_code IS NOT DISTINCT FROM ps.category_code
    JOIN store st ON st.store_no = ps.store_no
    LEFT JOIN category cat ON cat.category_code = ps.category_code
    ORDER BY pc.category_revenue DESC, category_name, ps.store_revenue DESC, st.store_name
"""


def _default_vendor(engine, start: date, end: date, county: str) -> str | None:
    top = _county_vendors(engine, start, end, county, limit=1)
    return str(top.iloc[0]["vendor_number"]) if len(top) else None


def category_store_shares(
    engine: sqlalchemy.Engine,
    period: str,
    county: str,
    vendor_number: str | None = None,
) -> pd.DataFrame:
    """Each store's share of every product category for one vendor in one county.

    Net of returns. Columns: vendor_number, category_code, category_name,
    store_no, store_name, store_revenue, category_revenue, share (a fraction,
    so 0.1976 is 19.76%). The shares of one category add up to 100% across the
    county's stores. Categories come highest-revenue first, and stores within a
    category highest first. `vendor_number=None` means the county's top vendor.
    """
    start, end = period_bounds(period)
    vendor = str(vendor_number) if vendor_number is not None else _default_vendor(engine, start, end, county)
    if vendor is None:
        return pd.DataFrame(columns=[
            "vendor_number", "category_code", "category_name", "store_no",
            "store_name", "store_revenue", "category_revenue", "share",
        ])
    params = {"start": start, "end": end, "county": county, "vendor": vendor}
    return read_sql(engine, _CATEGORY_STORE_SQL, params)


def category_tiles(
    engine: sqlalchemy.Engine,
    period: str,
    county: str,
    vendor_number: str | None = None,
) -> pd.DataFrame:
    """The Screen 2 category tile figures in one row, net of returns.

    Columns: vendor_number, vendor_name, top_category_name, top_category_revenue,
    vendor_revenue (the vendor's revenue in the county), top_category_share
    (a fraction, so 0.263 is 26.3%), category_count, average_category_share
    (1 / category_count). `vendor_number=None` means the county's top vendor.
    Empty values when the vendor has no sales there.
    """
    start, end = period_bounds(period)
    vendor = str(vendor_number) if vendor_number is not None else _default_vendor(engine, start, end, county)
    out = {
        "vendor_number": vendor, "vendor_name": None,
        "top_category_name": None, "top_category_revenue": None,
        "vendor_revenue": None, "top_category_share": None,
        "category_count": 0, "average_category_share": None,
    }
    shares = category_store_shares(engine, period, county, vendor)
    if len(shares):
        # One row per category code (shared names such as IMPORTED VODKAS can
        # have two codes); lines with no code form one "Uncategorized" group.
        cats = shares.groupby("category_code", sort=False, dropna=False).agg(
            name=("category_name", "first"), revenue=("category_revenue", "first")
        )
        total = cats["revenue"].sum()
        vendors = _county_vendors(engine, start, end, county)
        match = vendors[vendors["vendor_number"].astype(str) == vendor]
        out["vendor_name"] = match.iloc[0]["vendor_name"] if len(match) else None
        out["top_category_name"] = cats.iloc[0]["name"]
        out["top_category_revenue"] = cats.iloc[0]["revenue"]
        out["vendor_revenue"] = total
        out["top_category_share"] = cats.iloc[0]["revenue"] / total if total else None
        out["category_count"] = len(cats)
        out["average_category_share"] = 1 / len(cats)
    return pd.DataFrame([out])


# ---------------------------------------------------------------------------
# Issue #25: the choices the county, vendor, and category pickers offer
# ---------------------------------------------------------------------------

def county_choices(engine: sqlalchemy.Engine) -> pd.DataFrame:
    """The counties a viewer can pick, one row each, in alphabetical order.

    Columns: county_name. Only real counties: there is no "all counties" row.
    """
    sql = """
        SELECT c.county_name
        FROM county c
        WHERE c.county_fips IN (
            SELECT st.county_fips FROM store st
            WHERE EXISTS (SELECT 1 FROM sales s WHERE s.store_no = st.store_no))
        ORDER BY c.county_name
    """
    return read_sql(engine, sql)


def vendor_choices(engine: sqlalchemy.Engine, period: str, county: str) -> pd.DataFrame:
    """Every vendor with sales in one county and period, highest revenue first.

    Net of returns. Columns: vendor_number, vendor_name, revenue. The first row
    is the picker's default (the county's top vendor).
    """
    start, end = period_bounds(period)
    return _county_vendors(engine, start, end, county)


_CATEGORY_CHOICES_SQL = """
    SELECT s.category_code,
           COALESCE(cat.category_name, 'Uncategorized') AS category_name,
           SUM(s.sale_dollars) AS revenue
    FROM sales s
    JOIN store st ON st.store_no = s.store_no
    JOIN county c ON c.county_fips = st.county_fips
    LEFT JOIN category cat ON cat.category_code = s.category_code
    WHERE s.ordered_on BETWEEN :start AND :end
      AND c.county_name = :county
      AND s.vendor_number = :vendor
    GROUP BY s.category_code, cat.category_name
    ORDER BY revenue DESC, category_name
"""


def category_choices(
    engine: sqlalchemy.Engine,
    period: str,
    county: str,
    vendor_number: str | None = None,
) -> pd.DataFrame:
    """Every category one vendor sells in one county and period, highest revenue first.

    Net of returns. Columns: category_code, category_name, revenue. The first
    row is the picker's default (the vendor's top category).
    `vendor_number=None` means the county's top vendor.
    """
    start, end = period_bounds(period)
    vendor = str(vendor_number) if vendor_number is not None else _default_vendor(engine, start, end, county)
    if vendor is None:
        return pd.DataFrame(columns=["category_code", "category_name", "revenue"])
    return read_sql(engine, _CATEGORY_CHOICES_SQL,
                    {"start": start, "end": end, "county": county, "vendor": vendor})
