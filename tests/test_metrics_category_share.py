"""Issue #16: each store's share of a vendor's product categories in a county.

Figures are checked against independent SQL written here, which finds the
county through the county table instead of joining it the way the code under
test does.
"""

import pytest

from dashboard import metrics
from dashboard.metrics import read_sql

LATEST = "Latest year"
ALL_DATA = "All available data"
DIAGEO = "260"

INDEPENDENT_CATEGORY_STORE = """
    SELECT s.category_code, s.store_no, SUM(s.sale_dollars) AS revenue
    FROM sales s
    WHERE s.ordered_on BETWEEN :start AND :end
      AND s.vendor_number = :vendor
      AND s.store_no IN (
            SELECT st.store_no FROM store st
            WHERE st.county_fips = (SELECT county_fips FROM county WHERE county_name = :county))
    GROUP BY s.category_code, s.store_no
"""


def test_ac6_shares_sum_to_100(engine):
    shares = metrics.category_store_shares(engine, LATEST, "POLK")  # default vendor
    assert set(shares["vendor_number"].astype(str)) == {DIAGEO}
    assert len(shares) > 0
    sums = shares.groupby("category_name")["share"].sum()
    for name, total in sums.items():
        assert total == pytest.approx(1.0, abs=1e-9), name


def test_ac6_vendor_defaults_to_top_vendor(engine):
    chosen = metrics.category_store_shares(engine, LATEST, "POLK", DIAGEO)
    default = metrics.category_store_shares(engine, LATEST, "POLK")
    assert len(chosen) == len(default)
    assert metrics.category_tiles(engine, LATEST, "POLK").iloc[0]["vendor_name"] == "DIAGEO AMERICAS"


def test_ac13_diageo_canadian_whiskies(engine):
    shares = metrics.category_store_shares(engine, LATEST, "POLK", DIAGEO)
    top_name = shares.iloc[0]["category_name"]
    assert top_name == "CANADIAN WHISKIES"
    top = shares[shares["category_name"] == top_name].head(3)
    assert list(top["store_name"]) == [
        "HY-VEE #3 / BDI / DES MOINES",
        "CENTRAL CITY 2",
        "HY-VEE FOOD STORE / URBANDALE",
    ]
    assert [round(float(v) * 100, 2) for v in top["share"]] == [19.76, 13.23, 5.36]
    assert [round(float(v), 2) for v in top["store_revenue"]] == [
        1028350.02,
        688611.74,
        278926.68,
    ]
    assert round(float(top.iloc[0]["category_revenue"]), 2) == 5203003.44


@pytest.mark.parametrize(
    "period, county, vendor, start, end",
    [
        (LATEST, "POLK", DIAGEO, "2025-10-01", "2026-09-30"),
        (LATEST, "LINN", DIAGEO, "2025-10-01", "2026-09-30"),
        (ALL_DATA, "SCOTT", "260", "2023-01-02", "2026-09-30"),
    ],
)
def test_ac6_store_category_revenue_reconciles(engine, period, county, vendor, start, end):
    on_screen = metrics.category_store_shares(engine, period, county, vendor)
    expected = read_sql(
        engine,
        INDEPENDENT_CATEGORY_STORE,
        {"start": start, "end": end, "county": county, "vendor": vendor},
    )
    assert len(on_screen) == len(expected)
    shown = {
        (None if r.category_code is None or r.category_code != r.category_code else str(r.category_code),
         int(r.store_no)): round(float(r.store_revenue), 2)
        for r in on_screen.itertuples()
    }
    for row in expected.itertuples():
        code = None if row.category_code is None or row.category_code != row.category_code else str(row.category_code)
        assert shown[(code, int(row.store_no))] == round(float(row.revenue), 2)


def test_ac16_top_category_vs_average(engine):
    t = metrics.category_tiles(engine, LATEST, "POLK", DIAGEO).iloc[0]
    assert t["top_category_name"] == "CANADIAN WHISKIES"
    assert round(float(t["top_category_revenue"]), 2) == 5203003.44
    assert round(float(t["vendor_revenue"]), 2) == 19789950.42
    assert round(float(t["top_category_share"]) * 100, 1) == 26.3
    assert int(t["category_count"]) == 30
    assert round(float(t["average_category_share"]) * 100, 1) == 3.3


def test_uncategorized_lines_are_labelled(engine):
    # Lines with no category code must show as "Uncategorized", never blank.
    shares = metrics.category_store_shares(engine, ALL_DATA, "POLK", DIAGEO)
    assert shares["category_name"].notna().all()
    assert (shares["category_name"] != "").all()


INDEPENDENT_VENDOR_COUNTY = """
    SELECT COUNT(DISTINCT s.category_code) AS codes,
           SUM(s.sale_dollars) AS revenue
    FROM sales s
    WHERE s.ordered_on BETWEEN :start AND :end
      AND s.vendor_number = :vendor
      AND s.store_no IN (
            SELECT st.store_no FROM store st
            WHERE st.county_fips = (SELECT county_fips FROM county WHERE county_name = :county))
"""


def test_issue37_tile_groups_by_code_not_name(engine):
    # Vendor 370 in Polk sells IMPORTED VODKAS under two codes (1032000 and
    # 1032100). They are two categories, so the tile must not merge them.
    t = metrics.category_tiles(engine, ALL_DATA, "POLK", "370").iloc[0]
    expected = read_sql(
        engine, INDEPENDENT_VENDOR_COUNTY,
        {"start": "2023-01-02", "end": "2026-09-30", "county": "POLK", "vendor": "370"},
    ).iloc[0]
    assert round(float(t["vendor_revenue"]), 2) == round(float(expected["revenue"]), 2)
    uncategorized = 1 if int(
        read_sql(
            engine,
            "SELECT COUNT(*) AS n FROM sales s WHERE s.vendor_number = '370' AND s.category_code IS NULL "
            "AND s.ordered_on BETWEEN '2023-01-02' AND '2026-09-30' AND s.store_no IN "
            "(SELECT st.store_no FROM store st WHERE st.county_fips = "
            "(SELECT county_fips FROM county WHERE county_name = 'POLK'))",
            None,
        ).iloc[0]["n"]
    ) else 0
    assert int(t["category_count"]) == int(expected["codes"]) + uncategorized
    # both IMPORTED VODKAS codes are present in the store shares
    shares = metrics.category_store_shares(engine, ALL_DATA, "POLK", "370")
    vodka_codes = set(shares[shares["category_name"] == "IMPORTED VODKAS"]["category_code"].astype(str))
    assert vodka_codes == {"1032000", "1032100"}
