"""Issue #13: store revenue and store units, net of returns.

Each figure is checked against an independent SQL answer written here with
its own dates, so the test does not borrow the code it is checking.
"""

import datetime as dt
from decimal import Decimal

import pandas as pd
import pytest

from dashboard import metrics
from dashboard.metrics import read_sql

from conftest import scalar

LATEST = "Latest year"
ALL_DATA = "All available data"


def test_ac1_top_stores_by_revenue(engine):
    top = metrics.store_revenue(engine, LATEST).head(3)
    assert list(top["store_name"]) == [
        "HY-VEE #3 / BDI / DES MOINES",
        "CENTRAL CITY 2",
        "ANOTHER ROUND / DEWITT",
    ]
    assert [round(float(v), 2) for v in top["revenue"]] == [
        13435462.77,
        12993439.99,
        6319475.04,
    ]
    assert top.loc[0, "county_name"] == "POLK"
    assert top.loc[2, "county_name"] == "CLINTON"


def test_ac2_top_stores_by_units(engine):
    top = metrics.store_units(engine, LATEST).head(3)
    assert list(top["store_name"]) == [
        "HY-VEE #3 / BDI / DES MOINES",
        "CENTRAL CITY 2",
        "HY-VEE WINE AND SPIRITS #1 (1281) / IOWA CITY",
    ]
    assert [int(v) for v in top["units"]] == [695287, 656620, 388164]


INDEPENDENT_TOTALS = """
    SELECT s.store_no,
           SUM(s.sale_dollars) AS revenue,
           SUM(s.bottles_sold) AS units
    FROM sales s
    JOIN store st ON st.store_no = s.store_no
    JOIN county c ON c.county_fips = st.county_fips
    WHERE s.ordered_on BETWEEN :start AND :end
      AND (CAST(:county AS text) IS NULL OR c.county_name = :county)
    GROUP BY s.store_no
"""


@pytest.mark.parametrize(
    "period, county, start, end",
    [
        (LATEST, None, "2025-10-01", "2026-09-30"),
        (LATEST, "POLK", "2025-10-01", "2026-09-30"),
        (ALL_DATA, None, "2023-01-02", "2026-09-30"),
        (ALL_DATA, "CLINTON", "2023-01-02", "2026-09-30"),
    ],
)
def test_ac4_revenue_units_reconcile(engine, period, county, start, end):
    expected = read_sql(
        engine,
        INDEPENDENT_TOTALS,
        {"start": dt.date.fromisoformat(start), "end": dt.date.fromisoformat(end), "county": county},
    ).set_index("store_no")

    revenue = metrics.store_revenue(engine, period, county).set_index("store_no")
    units = metrics.store_units(engine, period, county).set_index("store_no")

    assert len(expected) > 0
    assert set(revenue.index) == set(expected.index) == set(units.index)
    # Returns are negative lines inside the sums, so a store can even go below zero.
    for store_no, row in expected.iterrows():
        assert Decimal(str(revenue.loc[store_no, "revenue"])) == pytest.approx(
            Decimal(str(row["revenue"])), abs=Decimal("0.005")
        )
        assert int(units.loc[store_no, "units"]) == int(row["units"])


def test_ac4_county_filter_only_shows_that_county(engine):
    polk = metrics.store_revenue(engine, LATEST, "POLK")
    assert set(polk["county_name"]) == {"POLK"}
    assert list(polk["store_name"][:2]) == ["HY-VEE #3 / BDI / DES MOINES", "CENTRAL CITY 2"]


def test_ac12_period_bounds(engine):
    assert metrics.period_bounds(LATEST) == (dt.date(2025, 10, 1), dt.date(2026, 9, 30))
    assert metrics.period_bounds(ALL_DATA) == (dt.date(2023, 1, 2), dt.date(2026, 9, 30))
    with pytest.raises(ValueError):
        metrics.period_bounds("Last week")

    # The database does hold October 2026, and it must stay out of every period.
    october = scalar(
        engine, "SELECT COUNT(*) FROM sales WHERE ordered_on > DATE '2026-09-30'"
    )
    assert october > 0

    for period, first_day in [(LATEST, "2025-10-01"), (ALL_DATA, "2023-01-02")]:
        total = metrics.store_revenue(engine, period)["revenue"].astype(float).sum()
        independent = scalar(
            engine,
            "SELECT SUM(sale_dollars) FROM sales "
            "WHERE ordered_on >= :first AND ordered_on < DATE '2026-10-01'",
            {"first": dt.date.fromisoformat(first_day)},
        )
        assert total == pytest.approx(float(independent), abs=0.01)


# Independent answers for the Screen 1 tiles, written with their own dates.
_TOP10_SHARE = """
    WITH t AS (
        SELECT s.store_no, SUM(s.sale_dollars) AS rev
        FROM sales s
        JOIN store st ON st.store_no = s.store_no
        JOIN county c ON c.county_fips = st.county_fips
        WHERE s.ordered_on BETWEEN :start AND :end
          AND (CAST(:county AS text) IS NULL OR c.county_name = :county)
        GROUP BY s.store_no
    ), top AS (SELECT rev FROM t ORDER BY rev DESC LIMIT 10)
    SELECT (SELECT SUM(rev) FROM top) AS top10, (SELECT SUM(rev) FROM t) AS total
"""


def test_ac14_store_tiles(engine):
    tiles = metrics.store_tiles(engine, LATEST).iloc[0]
    assert round(float(tiles["top10_avg_revenue"]), 2) == 6084139.96
    assert round(float(tiles["top_store_revenue"]), 2) == 13435462.77
    assert round(float(tiles["top10_share"]) * 100, 1) == 14.6
    assert round(float(tiles["prior_top10_share"]) * 100, 1) == 14.5
    assert round(float(tiles["top10_revenue"]), 2) == 60841399.59
    assert round(float(tiles["total_revenue"]), 2) == 417853316.54
    assert round(float(tiles["prior_top10_revenue"]), 2) == 62889493.05
    assert round(float(tiles["prior_total_revenue"]), 2) == 432419289.55
    assert int(tiles["stores_in_selection"]) == 2260
    assert round(float(tiles["top10_avg_units"])) == 329877
    assert int(tiles["top_store_units"]) == 695287

    # Reconcile the share against an independent query, this year and last.
    for col, start, end in [
        ("top10_share", "2025-10-01", "2026-09-30"),
        ("prior_top10_share", "2024-10-01", "2025-09-30"),
    ]:
        row = read_sql(
            engine,
            _TOP10_SHARE,
            {"start": dt.date.fromisoformat(start), "end": dt.date.fromisoformat(end), "county": None},
        ).iloc[0]
        assert float(tiles[col]) == pytest.approx(float(row["top10"]) / float(row["total"]), abs=1e-9)


def test_ac14_store_tiles_county_filter(engine):
    tiles = metrics.store_tiles(engine, LATEST, "POLK").iloc[0]
    row = read_sql(
        engine,
        _TOP10_SHARE,
        {"start": dt.date(2025, 10, 1), "end": dt.date(2026, 9, 30), "county": "POLK"},
    ).iloc[0]
    assert float(tiles["top10_share"]) == pytest.approx(float(row["top10"]) / float(row["total"]), abs=1e-9)
    stores = metrics.store_revenue(engine, LATEST, "POLK")
    assert int(tiles["stores_in_selection"]) == len(stores)


def test_ac20_prior_year_na(engine):
    assert metrics.prior_period_bounds(LATEST) == (dt.date(2024, 10, 1), dt.date(2025, 9, 30))
    assert metrics.prior_period_bounds(ALL_DATA) is None
    tiles = metrics.store_tiles(engine, ALL_DATA).iloc[0]
    assert pd.isna(tiles["prior_top10_share"])
    assert pd.isna(tiles["prior_top10_revenue"])
    assert pd.isna(tiles["prior_total_revenue"])
    # The current-period tiles still work.
    assert int(tiles["stores_in_selection"]) > 0
