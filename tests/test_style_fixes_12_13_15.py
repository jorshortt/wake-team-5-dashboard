"""Issue #63: dashboard review findings 12, 13 and 15 (colors, badges, wording).

These run without the database.
"""
import pandas as pd
from streamlit.testing.v1 import AppTest

from dashboard import charts
from tests.test_screen_growth import screen4  # noqa: F401  (the Screen 4 fixture)


def _direction(metric):
    """The arrow a tile shows: UP, DOWN, or NONE."""
    return type(metric.proto).MetricDirection.Name(metric.proto.direction)


def test_a_tile_with_no_comparison_shows_no_arrow():  # finding 12
    def page():
        from dashboard import charts

        charts.kpi_row([
            {"label": "Top grower", "value": 5.393, "kind": "change", "delta": None,
             "versus": "in Q2 2026"},
        ])

    app = AppTest.from_function(page).run()
    assert app.metric[0].delta == "n/a in Q2 2026"
    assert _direction(app.metric[0]) == "NONE"


def test_a_neutral_tile_is_gray(): # finding 12: comparing with an average is not good news
    def page():
        from dashboard import charts

        charts.kpi_row([
            {"label": "Top store revenue", "value": 100.0, "kind": "money", "delta": 40.0,
             "versus": "vs top-10 average", "neutral": True},
        ])

    app = AppTest.from_function(page).run()
    gray = type(app.metric[0].proto).MetricColor.Value("GRAY")
    assert app.metric[0].proto.color == gray


def test_comparisons_that_are_not_changes_over_time_are_marked_neutral():  # finding 12
    source = open("streamlit_app.py", encoding="utf-8").read()
    for versus in ('"vs top-10 average"', '"vs 5-vendor average"', "average category", '"vs 2nd place"'):
        start = source.index(versus)
        block = source[start - 400:start + 300]
        assert '"neutral": True' in block, f"The tile compared {versus} is not gray"


def test_bars_can_share_the_colors_of_the_squares():  # finding 13
    df = pd.DataFrame({"store": ["A", "B", "C", "D"], "share": [0.4, 0.3, 0.2, 0.1]})
    fig = charts.ranked_bar(df, "store", "share", kind="percent",
                            lead_colors=[charts.ACCENT, charts.ACCENT_MID, charts.ACCENT_LIGHT])
    assert list(fig.data[0].marker.color) == [
        charts.ACCENT, charts.ACCENT_MID, charts.ACCENT_LIGHT, charts.NEUTRAL]


def test_dewitt_keeps_its_capital_w():  # finding 15
    assert charts.name_title("ANOTHER ROUND / DEWITT") == "Another Round / DeWitt"


def test_shown_names_have_single_spaces():  # finding 15
    assert charts.display_name("SAZERAC COMPANY  INC") == "Sazerac Company Inc"


def test_loss_table_keeps_cents():  # finding 15
    def page():
        import pandas as pd
        from dashboard import charts

        charts.loss_table(pd.DataFrame({
            "store_name": ["A"], "previous_revenue": [1000.5], "revenue": [500.25],
            "lost": [500.25], "pct_change": [-0.5]}), "Q2 2026", "Q3 2026")

    app = AppTest.from_function(page).run()
    html = " ".join(str(h.value) for h in app.get("html"))
    assert "$500.25" in html and "$1,000.50" in html


def test_growth_headlines_have_no_double_negative(screen4):  # finding 15
    for headline in screen4.subheader:
        assert "up to -" not in headline.value and "up to +" not in headline.value, headline.value
