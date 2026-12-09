"""Make it yours (Issue #29): the numbers on the five added charts.

Each is checked against an independent SQL answer straight from the sales
table, or, for rounding, against small made-up inputs.
"""

import pytest

from dashboard import charts, metrics
from dashboard.metrics import read_sql


def test_prior_year_revenue_per_store(engine):
    ours = metrics.prior_store_revenue(engine, metrics.LATEST_YEAR).set_index("store_no")["revenue"]
    theirs = read_sql(engine, """
        SELECT store_no, SUM(sale_dollars) AS total FROM sales
        WHERE ordered_on >= DATE '2024-10-01' AND ordered_on < DATE '2025-10-01'
        GROUP BY store_no ORDER BY total DESC LIMIT 50
    """)
    assert [round(float(ours[n]), 2) for n in theirs["store_no"]] == [round(float(t), 2) for t in theirs["total"]]


def test_all_data_has_no_prior_year(engine):
    assert metrics.prior_store_revenue(engine, metrics.ALL_DATA).empty


@pytest.mark.parametrize("quarter, before, start, end", [
    ("Q3 2026", "2026-04-01", "2026-07-01", "2026-10-01"),
    ("Q1 2026", "2025-10-01", "2026-01-01", "2026-04-01"),
])
def test_balance_totals(engine, quarter, before, start, end):
    ours = metrics.quarterly_change(engine, metrics.LATEST_YEAR, quarter)
    theirs = read_sql(engine, """
        WITH cur AS (SELECT store_no, SUM(sale_dollars) AS total FROM sales
                     WHERE ordered_on >= CAST(:start AS date) AND ordered_on < CAST(:end AS date)
                     GROUP BY store_no),
             prev AS (SELECT store_no, SUM(sale_dollars) AS total FROM sales
                      WHERE ordered_on >= CAST(:before AS date) AND ordered_on < CAST(:start AS date)
                      GROUP BY store_no)
        SELECT SUM(GREATEST(cur.total - prev.total, 0)) AS gained,
               SUM(GREATEST(prev.total - cur.total, 0)) AS lost,
               SUM(prev.total) AS previous
        FROM cur JOIN prev ON prev.store_no = cur.store_no
        WHERE prev.total >= 5000
    """, {"before": before, "start": start, "end": end}).iloc[0]
    for name in ("gained", "lost", "previous"):
        assert ours[f"eligible_{name}"] == pytest.approx(float(theirs[name]), abs=0.01)


@pytest.mark.parametrize("shares", [[0.1976, 0.1323, 0.0536, 0.6165], [1 / 3, 1 / 3, 1 / 3, 0], [1.0, 0]])
def test_waffle_is_always_100_squares(shares):
    counts = charts.squares(shares)
    assert sum(counts) == 100
    assert all(abs(n - 100 * s) < 1 for n, s in zip(counts, shares))


def test_short_numbers():
    assert [charts.short(v) for v in (2153874, 985258, 45200, 806)] == ["2.2M", "985k", "45k", "806"]
    assert charts.short(-437018, money=True) == "-$437k"


def test_minis_total_in_polk(engine):
    """Screen 3's "Minis together" label adds up every bottle of 200 mL or less."""
    sizes = metrics.bottle_size_units(engine, metrics.LATEST_YEAR, "POLK")
    ours = sizes.loc[sizes["bottle_volume_ml"].astype(float) <= 200, "units"].sum()
    theirs = read_sql(engine, """
        SELECT SUM(bottles_sold) AS total FROM sales
        WHERE ordered_on >= DATE '2025-10-01' AND ordered_on < DATE '2026-10-01' AND bottle_volume_ml <= 200
          AND store_no IN (SELECT st.store_no FROM store st WHERE st.county_fips =
                           (SELECT county_fips FROM county WHERE county_name = 'POLK'))
    """).iloc[0]["total"]
    assert int(ours) == int(theirs)


@pytest.mark.parametrize("name, shown", [
    ("HY-VEE #3 / BDI / DES MOINES", "Hy-Vee #3 / BDI / Des Moines"),
    ("HY-VEE FAST AND FRESH #5 (7584) / URBANDALE", "Hy-Vee Fast and Fresh #5 (7584) / Urbandale"),
    ("CASEY'S  #4553 / CEDAR FALLS", "Casey's  #4553 / Cedar Falls"),
    ("PERNOD RICARD USA", "Pernod Ricard USA"),
    ("COCKTAILS/RTD", "Cocktails/RTD"),
    ("THE GAS SPOT  #5515 / HIAWATHA", "The Gas Spot  #5515 / Hiawatha"),
])
def test_names_read_like_titles(name, shown):
    assert charts.name_title(name) == shown


@pytest.mark.parametrize("table", ["store", "vendor", "category"])
def test_titles_change_only_capitals(engine, table):
    names = read_sql(engine, f"SELECT {table}_name AS name FROM {table}")["name"]
    assert [charts.name_title(n).upper() for n in names] == names.tolist()
