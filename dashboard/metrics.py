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
