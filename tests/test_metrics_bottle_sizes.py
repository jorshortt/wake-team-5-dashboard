"""Issue #17: units sold by bottle size in a county, and the Screen 3 tiles.

The reconciliation tests check each figure against an independent SQL answer
that finds the county through the county table instead of joining it the way
the code under test does.
"""

import pytest

from dashboard import metrics
from dashboard.metrics import read_sql

LATEST = "Latest year"
ALL_DATA = "All available data"


def test_ac8_polk_bottle_sizes(engine):
    sizes = metrics.bottle_size_units(engine, LATEST, "POLK")
    top3 = sizes.head(3)
    assert [int(v) for v in top3["bottle_volume_ml"]] == [750, 1000, 100]
    assert [int(v) for v in top3["units"]] == [2153874, 1049799, 985258]


INDEPENDENT_SIZE_UNITS = """
    SELECT s.bottle_volume_ml, SUM(s.bottles_sold) AS units
    FROM sales s
    WHERE s.ordered_on BETWEEN :start AND :end
      AND s.store_no IN (
            SELECT st.store_no FROM store st
            WHERE st.county_fips = (SELECT county_fips FROM county WHERE county_name = :county))
    GROUP BY s.bottle_volume_ml
    ORDER BY units DESC
"""


@pytest.mark.parametrize(
    "period, county, start, end",
    [
        (LATEST, "POLK", "2025-10-01", "2026-09-30"),
        (LATEST, "LINN", "2025-10-01", "2026-09-30"),
        (ALL_DATA, "SCOTT", "2023-01-02", "2026-09-30"),
    ],
)
def test_ac8_bottle_size_units_reconcile(engine, period, county, start, end):
    on_screen = metrics.bottle_size_units(engine, period, county)
    expected = read_sql(
        engine, INDEPENDENT_SIZE_UNITS, {"start": start, "end": end, "county": county}
    )
    assert len(on_screen) == len(expected)
    shown = {float(r.bottle_volume_ml): int(r.units) for r in on_screen.itertuples()}
    for row in expected.itertuples():
        assert shown[float(row.bottle_volume_ml)] == int(row.units)
    # the list is ranked, highest units first
    assert list(on_screen["units"]) == sorted(on_screen["units"], reverse=True)


def test_ac18_bottle_size_tiles(engine):
    t = metrics.bottle_size_tiles(engine, LATEST, "POLK").iloc[0]
    assert int(t["top_size_ml"]) == 750
    assert int(t["second_size_ml"]) == 1000
    assert int(t["top_units"]) == 2153874
    assert int(t["second_units"]) == 1049799
    assert int(t["lead_units"]) == 1104075
    assert int(t["county_units"]) == 6787564
    assert round(float(t["top_share"]) * 100, 1) == 31.7
    assert int(t["prior_top_units"]) == 2174023
    assert int(t["prior_county_units"]) == 6896813
    assert round(float(t["prior_top_share"]) * 100, 1) == 31.5


def test_ac18_county_units_reconcile(engine):
    def total(start, end):
        return read_sql(
            engine,
            """SELECT SUM(bottles_sold) AS units FROM sales
               WHERE ordered_on BETWEEN :start AND :end
                 AND store_no IN (
                       SELECT store_no FROM store
                       WHERE county_fips = (SELECT county_fips FROM county
                                            WHERE county_name = :county))""",
            {"start": start, "end": end, "county": "POLK"},
        ).iloc[0]["units"]

    t = metrics.bottle_size_tiles(engine, LATEST, "POLK").iloc[0]
    assert int(t["county_units"]) == int(total("2025-10-01", "2026-09-30"))
    assert int(t["prior_county_units"]) == int(total("2024-10-01", "2025-09-30"))


# ---------------------------------------------------------------------------
# Edge cases added after the review of pull request #34 (findings 1, 2, 3).
# ---------------------------------------------------------------------------

import pandas as pd


def test_ac18_all_data_prior_year_is_na(engine):
    t = metrics.bottle_size_tiles(engine, ALL_DATA, "POLK").iloc[0]
    for column in ["prior_top_units", "prior_county_units", "prior_top_share"]:
        assert pd.isna(t[column]), column
    assert not pd.isna(t["top_units"])
    assert not pd.isna(t["lead_units"])


def test_ac18_county_with_no_sales_gives_blank_tiles(engine):
    assert len(metrics.bottle_size_units(engine, LATEST, "NOWHERE")) == 0
    t = metrics.bottle_size_tiles(engine, LATEST, "NOWHERE").iloc[0]
    for column in t.index:
        assert pd.isna(t[column]), column


def test_ac8_tied_sizes_are_ranked_by_size(engine):
    # In Crawford, two sizes sold exactly 46 units in the latest year.
    sizes = metrics.bottle_size_units(engine, LATEST, "CRAWFORD")
    tied = sizes[sizes["units"] == 46]
    assert len(tied) == 2
    assert list(tied["bottle_volume_ml"]) == sorted(tied["bottle_volume_ml"])


def test_ac8_no_sales_line_is_missing_its_bottle_size(engine):
    missing = read_sql(
        engine, "SELECT COUNT(*) AS n FROM sales WHERE bottle_volume_ml IS NULL"
    ).iloc[0]["n"]
    assert int(missing) == 0
