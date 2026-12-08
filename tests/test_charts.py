"""The house style holds: the chart helpers draw what design.md promises.

These run without the database. They guard the rules every view relies on,
so a change to dashboard/charts.py that breaks one shows up here first.
"""

import pandas as pd
from streamlit.testing.v1 import AppTest

from dashboard import charts

REGIONS = pd.DataFrame(
    {"region": ["North", "South", "East", "West"], "sales": [80.0, 830.0, 380.0, 260.0]}
)


def test_numbers_are_written_the_house_way():
    assert charts.fmt(1234.4, "money") == "$1,234"
    assert charts.fmt(5.65, "money") == "$5.65"  # small amounts keep their cents
    assert charts.fmt(1234, "count") == "1,234"
    assert charts.fmt(0.1234, "percent") == "12.3%"


def test_ranked_bar_puts_the_largest_on_top_in_the_accent():
    fig = charts.ranked_bar(REGIONS, "region", "sales")
    bar = fig.data[0]
    assert fig.layout.yaxis.categoryorder == "total ascending"  # largest drawn on top
    assert list(bar.y) == ["South", "East", "West", "North"]
    assert list(bar.marker.color) == [charts.ACCENT] + [charts.NEUTRAL] * 3


def test_ranked_bar_can_highlight_another_item():
    fig = charts.ranked_bar(REGIONS, "region", "sales", highlight="North")
    colors = dict(zip(fig.data[0].y, fig.data[0].marker.color))
    assert colors["North"] == charts.ACCENT
    assert colors["South"] == charts.NEUTRAL


def test_ranked_bar_keeps_only_the_top_items():
    fig = charts.ranked_bar(REGIONS, "region", "sales", top=2)
    assert list(fig.data[0].y) == ["South", "East"]


def test_trend_line_labels_the_latest_value():
    months = pd.DataFrame(
        {"month": pd.to_datetime(["2026-02-01", "2026-01-01"]), "orders": [120, 100]}
    )
    fig = charts.trend_line(months, "month", "orders", kind="count")
    assert fig.layout.annotations[0].text == "120"


def test_headline_shows_two_dollar_amounts_as_text_not_a_formula():
    def page():
        from dashboard import charts

        charts.headline("Growers added $5, shrinkers lost $7", "From $1 to $2")

    app = AppTest.from_function(page).run()
    assert app.subheader[0].value == "Growers added \\$5, shrinkers lost \\$7"
    assert app.caption[0].value == "From \\$1 to \\$2"


def test_kpi_row_shows_each_tile_with_its_comparison():
    def page():
        from dashboard import charts

        charts.kpi_row(
            [
                {"label": "Revenue", "value": 2328.6, "kind": "money", "delta": 12.9, "versus": "vs last year"},
                {"label": "Customers", "value": 59, "kind": "count"},
            ]
        )

    app = AppTest.from_function(page).run()
    assert [m.value for m in app.metric] == ["$2,329", "59"]
    assert app.metric[0].delta == "+$13 vs last year"


def test_items_sharing_a_label_keep_their_own_bars():
    # Two different stores with one name must not merge into one bar.
    stores = pd.DataFrame({
        "store_name": ["HY-VEE", "HY-VEE", "FAREWAY"],
        "store_no": ["2521", "4829", "3100"],
        "revenue": [900.0, 700.0, 800.0],
    })
    fig = charts.ranked_bar(stores, "store_name", "revenue", key="store_no", key_word="store")
    assert sorted(fig.data[0].y) == ["FAREWAY", "HY-VEE (store 2521)", "HY-VEE (store 4829)"]


# Screen 4 (Issue #22): changes with their sign, dollar losses, and shrinkers.
CHANGES = pd.DataFrame(
    {"store": ["Up", "Flat", "Down", "Way down"], "change": [0.25, 0.0, -0.40, -0.90]}
)


def test_changes_and_losses_are_written_with_their_sign():
    assert charts.fmt(5.393, "change") == "+539.3%"
    assert charts.fmt(-0.994, "change") == "-99.4%"
    assert charts.fmt(-2680.81, "money") == "-$2,681"  # the minus sign before the dollar sign
    assert charts.fmt(-5.65, "money") == "-$5.65"


def test_ranked_bar_can_rank_the_biggest_losses_with_one_color():
    fig = charts.ranked_bar(CHANGES, "store", "change", kind="change", top=2,
                            smallest=True, color=charts.NEGATIVE)
    bar = fig.data[0]
    assert list(bar.y) == ["Way down", "Down"]  # only the two most negative
    assert fig.layout.yaxis.categoryorder == "total descending"  # most negative drawn on top
    assert list(bar.marker.color) == [charts.NEGATIVE] * 2


def test_kpi_row_says_n_a_when_a_comparison_has_no_number():
    def page():
        from dashboard import charts

        charts.kpi_row([
            {"label": "Top grower", "value": 5.393, "kind": "change", "delta": None,
             "versus": "in Q2 2026"},
            {"label": "Top shrinker", "value": -0.994, "kind": "change", "delta": 0.137,
             "versus": "in Q2 2026", "neutral": True},
        ])

    app = AppTest.from_function(page).run()
    assert [m.value for m in app.metric] == ["+539.3%", "-99.4%"]
    assert app.metric[0].delta == "n/a in Q2 2026"
    assert app.metric[1].delta == "+13.7% in Q2 2026"  # one sign, not "++"
    gray = type(app.metric[0].proto).MetricColor.Value("GRAY")
    assert [m.proto.color for m in app.metric] == [gray, gray]  # neither reads as good or bad news


def test_previous_quarter_label_crosses_the_year():
    from dashboard.metrics import previous_quarter_label

    assert previous_quarter_label("Q3 2026") == "Q2 2026"
    assert previous_quarter_label("Q1 2026") == "Q4 2025"
