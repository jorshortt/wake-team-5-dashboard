"""Every headline, number tile, and chart on the dashboard, in one house style.

design.md states the style rules in words; this module is where they live in
code. Views call these helpers instead of drawing charts directly, so a view
built by any teammate, in any session, looks like the rest of the dashboard.
To change the look, change the rule in design.md and the matching line here
(and the theme in .streamlit/config.toml), never one view at a time.
In Make it yours the look is the team's to change: change it here and in
design.md in the same commit.

Number kinds: "money" ($1,234, or $5.65 under $10), "count" (1,234),
"percent" (12.3%, from a fraction such as 0.123), "change" (a percent with
its sign: +539.3%, -99.4%).
"""

import re
from html import escape

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# The accent marks what the headline is about; everything else is neutral.
# Red is kept for a loss or a miss. The colors come from the logo: the
# bottle's navy is the accent and the text, and the pour's plum (PLUM, the
# same as primaryColor in .streamlit/config.toml) marks links, controls, and
# the cover's call to action. Plum stays off the charts: it sits too near red.
ACCENT = "#1E2A38"
PLUM = "#7B2D8B"
NEUTRAL = "#C3BECB"
NEGATIVE = "#B23B3B"
TEXT = "#1E2A38"
# Lighter steps of the navy, for a second and third item beside the accent.
ACCENT_MID = "#73839A"
ACCENT_LIGHT = "#A9B6C8"
FAINT = "#D8D2DF"
MINI = "#E8A465"  # small bottles on Screen 3: a soft orange, well away from the loss red

# Titles use the logo's lettering, which .streamlit/config.toml loads; everything
# else, chart labels and headline numbers included, is the plain sans serif.
TITLE_FONT = "'Playfair Display', Georgia, serif"
FONT = "'Source Sans', 'Source Sans Pro', sans-serif"

# d3 formats for chart labels, Python formats for headline numbers. Money
# under $10 keeps its cents: a $5.65 average order must not read as $6.
_D3 = {"money": "$,.0f", "count": ",.0f", "percent": ".1%", "cents": "$,.2f", "change": "+.1%"}
_PY = {"money": "${:,.0f}", "count": "{:,.0f}", "percent": "{:.1%}", "cents": "${:,.2f}",
       "change": "{:+.1%}"}


def _kind(kind: str, largest: float) -> str:
    return "cents" if kind == "money" and abs(largest) < 10 else kind


def fmt(value, kind: str) -> str:
    """One number written the house way, for headlines and captions.

    A dollar loss puts its minus sign before the dollar sign: -$2,681.
    """
    value = float(value)
    precision = _kind(kind, value)
    if precision in ("money", "cents") and value < 0:
        return "-" + _PY[precision].format(-value)
    return _PY[precision].format(value)


def brand() -> None:
    """The logo's font on the cover's big line, even digits in every title, and a white card for the brief.

    Long text around a headline number wraps to a second line instead of being cut off.

    Playfair's own digits rise and dip like lowercase letters; lining-nums
    keeps every digit the same height, so numbers stay easy to compare.
    """
    st.html(f"""<style>
    h1, h2, h3, .brand-statement {{
        font-variant-numeric: lining-nums !important;
    }}
    .brand-statement {{
        font-family: {TITLE_FONT} !important;
    }}
    .st-key-brief {{
        background: white;
    }}
    [data-testid="stMetricLabel"] *, [data-testid="stMetricDelta"], [data-testid="stMetricDelta"] * {{
        white-space: normal !important;
        overflow: visible !important;
    }}
    </style>""")


def short(value, money: bool = False) -> str:
    """A rounded number for a chart label: 2.2M, 985k, 4.5k, 806; -$437k with money."""
    size = abs(float(value))
    if size >= 999_500:
        text = f"{size / 1e6:.1f}M"
    elif size >= 1000:
        text = f"{size / 1e3:.0f}k" if size >= 9_950 else f"{size / 1e3:.1f}k"
    else:
        text = f"{size:,.0f}"
    return ("-" if value < 0 else "") + ("$" if money else "") + text


# Store, vendor, and category names arrive in capitals. These abbreviations keep theirs; the small
# words go lowercase inside a name, as in a book title.
_ABBREVIATIONS = set("""
    ABC AJ BDI BP BWS CB CVS DK DM DSM DT EP EZ GB GD GK GM GP IA IB IGA II III IV JFK JJ JK JMC
    KC KJ LLC MK MLK MMDG NE NW PG PNP SA SE SK SNS SS SW TJ UNI US WDM XO
    ASW BGPL CEO CH CNI CNS CVI DBA DC DV EOD GPS JDSO LBD LL MHW MPL MS NV PBD PKGD RS RTD TCWC USA
    USDP WMC WRS XXX ZJ
""".split())
_SMALL_WORDS = {"AND", "BY", "IN", "OF", "ON", "THE", "TO"}


def name_title(name: str) -> str:
    """A store, vendor, or category name written like a book title: "Hy-Vee Fast and Fresh #5 (7584) / Urbandale".

    Only capitals change, so every name still matches its database spelling.
    """
    def part(text: str) -> str:
        words = list(re.finditer(r"[A-Z0-9]+(?:'S\b)?", text))

        def write(match) -> str:
            word = match.group()
            base, tail = (word[:-2], "'s") if word.endswith("'S") else (word, "")
            if base in _ABBREVIATIONS or re.fullmatch(r"\d+[A-Z]|[A-Z]\d+|\d+BP", base):
                return base + tail
            if base == "DEWITT":
                return "DeWitt" + tail
            if base == "ET" and text[match.end():].startswith(")"):  # the "(ET)" after a distillery's name
                return base
            inside = words[0].start() < match.start() < words[-1].start()
            if base in _SMALL_WORDS and inside:
                return base.lower() + tail
            if base.startswith("MC") and len(base) > 4:
                return "Mc" + base[2:].capitalize() + tail
            return base.capitalize() + tail

        return re.sub(r"[A-Z0-9]+(?:'S\b)?", write, text)

    # The store and its town are separate titles, split by a slash.
    return "/".join(part(text) for text in str(name).upper().split("/"))


def display_name(name: str) -> str:
    """A name as shown on screen: written like a title, with its spacing tidied ("INC" after one space)."""
    return " ".join(name_title(name).split())


def headline(takeaway: str, note: str = "") -> None:
    """A section's headline: the takeaway as a sentence, then what it measures.

    takeaway: the answer, with its number ("The South earns 35% of sales").
    note: the metric, its period, and its filters, from the spec.

    Streamlit reads the text between two dollar signs as a math formula, so
    each dollar sign is escaped to show as a plain "$".
    """
    st.subheader(takeaway.replace("$", "\\$"))
    if note:
        st.caption(note.replace("$", "\\$"))


def statement(fact: str, action: str) -> None:
    """The cover's one big line: a fact, then what to do about it in the logo's plum."""
    st.markdown(
        f'<p class="brand-statement" style="font-size:2.6rem;font-weight:700;line-height:1.2;margin:1.5rem 0 1rem">{fact} '
        f'<span style="color:{PLUM}">{action}</span></p>',
        unsafe_allow_html=True,
    )


def kpi_row(tiles: list[dict]) -> None:
    """A row of headline numbers, each against a comparison.

    Each tile is {"label", "value", "kind"} plus, optionally, "delta" (the
    change against the comparison, same kind, written to the same precision
    as the value) and "versus" (what it is compared with, such as "vs last
    year"). A tile that names a comparison but has no delta shows "n/a"
    against it, in gray. "neutral": True shows the delta in gray too, for a
    comparison whose rise or fall is neither good nor bad news on its own.
    "note" is a comparison in words, such as "of 90 stores", shown in gray
    with no sign or arrow.
    """
    for column, tile in zip(st.columns(len(tiles)), tiles):
        delta, color = None, "normal"
        if tile.get("delta") is not None:
            sign = "+" if float(tile["delta"]) >= 0 else "-"
            precision = _kind(tile["kind"], float(tile["value"]))
            # The sign is written here, so a change is formatted as a plain percent.
            precision = "percent" if precision == "change" else precision
            delta = sign + _PY[precision].format(abs(float(tile["delta"])))
            # A change too small for one decimal reads "+<0.1%", in gray, not a puzzling "+0.0%".
            if precision == "percent" and tile["delta"] and delta[1:] == "0.0%":
                delta, color = f"{sign}<0.1%", "off"
            if tile.get("versus"):
                delta += f" {tile['versus']}"
            if tile.get("neutral"):
                color = "off"
        elif tile.get("versus"):
            delta, color = f"n/a {tile['versus']}", "off"
        arrow = "off" if delta and delta.startswith("n/a") else "auto"
        if tile.get("note"):
            delta, color, arrow = tile["note"], "off", "off"
        column.metric(tile["label"], fmt(tile["value"], tile["kind"]), delta,
                      delta_color=color, delta_arrow=arrow)


def _tell_apart(data: pd.DataFrame, label: str, key: str, key_word: str = "") -> pd.DataFrame:
    """Add the key to labels that two items share, so their bars do not merge."""
    shared = data[label].duplicated(keep=False)
    tag = f" ({key_word} " if key_word else " ("
    return data.assign(**{label: data[label].where(
        ~shared, data[label] + tag + data[key].astype(str) + ")"
    )})


def ranked_bar(
    df: pd.DataFrame,
    label: str,
    value: str,
    kind: str = "money",
    highlight: str | None = None,
    top: int = 10,
    key: str | None = None,
    key_word: str = "",
    smallest: bool = False,
    color: str | None = None,
    lead_colors: list[str] | None = None,
) -> go.Figure:
    """Items ranked by size: horizontal bars, largest at the top.

    The highlighted item (the largest, unless named) gets the accent color;
    the rest stay neutral. Each bar carries its value, so the chart needs no
    axis numbers or gridlines.

    key: a column that tells items apart when two share a label (such as a
    store number). Only those items get it added, as "NAME (store 2521)" with
    key_word="store"; otherwise bars with one label would merge into one.

    smallest: rank the most negative values instead (such as the stores that
    shrank most), the most negative at the top.
    color: one color for every bar (such as NEGATIVE for losses) in place of
    the single highlighted bar.
    lead_colors: colors for the first bars, in order, so a chart can repeat the
    colors another chart gives the same items (the rest stay neutral).
    """
    data = df.nsmallest(top, value) if smallest else df.nlargest(top, value)
    if key is not None:
        data = _tell_apart(data, label, key, key_word)
    focus = highlight if highlight is not None else data.iloc[0][label]
    colors = [color or (ACCENT if item == focus else NEUTRAL) for item in data[label]]
    if lead_colors:
        colors = [*lead_colors, *[NEUTRAL] * len(data)][:len(data)]
    precision = _kind(kind, data[value].abs().max())
    d3 = _D3[precision]
    # Dollars and counts are abbreviated on the bars; hovering shows the exact figure.
    labels = ([short(v, money=precision == "money") for v in data[value]]
              if precision in ("money", "count") else None)
    fig = px.bar(data, x=value, y=label, orientation="h")
    fig.update_traces(
        marker_color=colors,
        text=labels,
        texttemplate=None if labels else f"%{{x:{d3}}}",
        # Negative bars grow toward the store names, so their labels go inside.
        textposition="auto" if smallest else "outside",
        cliponaxis=False,
        hovertemplate=f"%{{y}}: %{{x:{d3}}}<extra></extra>",
    )
    fig.update_yaxes(categoryorder="total descending" if smallest else "total ascending", title=None,
                     # Two fixed spaces keep the longest name clear of the chart's edge.
                     tickprefix="  ",
                     tickfont={"color": TEXT, "size": 14, "family": FONT})
    fig.update_xaxes(visible=False, rangemode="tozero")
    return _house(fig, height=max(240, 34 * len(data) + 60))


def year_pairs(df: pd.DataFrame, focus=None) -> go.Figure:
    """This year against last year for each store: two thin bars, last year's on top.

    df: store_no, store_name, revenue, prior (empty for a store with no sales last
    year, labeled "new"), largest revenue first. focus: the store_no whose bar gets
    the accent.
    """
    data = _tell_apart(df, "store_name", "store_no", "store")

    def label(row):
        now = short(row.revenue, money=True)
        if pd.isna(row.prior):
            return f"{now} (new)"
        change = row.revenue - row.prior
        if change < 0:
            return f'{now} <span style="color:{NEGATIVE}">({short(change, money=True)})</span>'
        return f"{now} (+{short(change, money=True)})"

    # This year is the chart's main series, so it comes first; the offsets place last year above it.
    fig = go.Figure([
        go.Bar(name="This year", x=data["revenue"], y=data["store_name"], orientation="h", offset=0.01, width=0.33,
               marker_color=[ACCENT if n == focus else ACCENT_MID for n in data["store_no"]],
               text=[label(row) for row in data.itertuples()]),
        go.Bar(name="Last year", x=data["prior"], y=data["store_name"], orientation="h", offset=-0.34, width=0.33,
               marker_color=NEUTRAL, text=["" if pd.isna(v) else short(v, money=True) for v in data["prior"]]),
    ])
    fig.update_traces(textposition="outside", cliponaxis=False, textfont_size=13,
                      hovertemplate="%{y}, %{fullData.name}: %{x:$,.0f}<extra></extra>")
    # Reversed, so the largest store and, within each pair, last year come first.
    fig.update_yaxes(autorange="reversed", title=None, tickprefix="\u00a0\u00a0",
                     tickfont={"color": TEXT, "size": 14, "family": FONT})
    # Room on the right for the longest label.
    fig.update_xaxes(visible=False, range=[0, 1.3 * float(data[["revenue", "prior"]].max().max())])
    return _house(fig, height=max(200, 50 * len(data) + 30))


def squares(shares: list[float]) -> list[int]:
    """Shares of a whole as squares out of 100, by largest remainder, so they total 100."""
    kept = [max(float(s), 0) for s in shares]
    exact = [100 * s / sum(kept) for s in kept]
    counts = [int(e) for e in exact]
    by_remainder = sorted(range(len(exact)), key=lambda i: exact[i] - counts[i], reverse=True)
    for i in by_remainder[:100 - sum(counts)]:
        counts[i] += 1
    return counts


def waffle(names: list[str], shares: list[float]) -> go.Figure:
    """Shares of a whole as 100 squares, filled in reading order, with a list beside them.

    Up to three named items, darkest first, then everything else in faint gray last.
    """
    colors = [ACCENT, ACCENT_MID, ACCENT_LIGHT][:len(names) - 1] + [FAINT]
    owner = [i for i, n in enumerate(squares(shares)) for _ in range(n)]
    # Positions are in pixels, so every square stays square.
    step, width, height = 24, 760, 244
    fig = go.Figure(go.Scatter(
        x=[12 + step * (i % 10) for i in range(100)], y=[14 + step * (i // 10) for i in range(100)],
        mode="markers", marker={"symbol": "square", "size": 21, "color": [colors[o] for o in owner]},
        text=[f"{names[o]}: {fmt(shares[o], 'percent')}" for o in owner],
        hovertemplate="%{text}<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=[290] * len(names), y=[70 + 34 * i for i in range(len(names))],
        mode="markers+text", textposition="middle right", hoverinfo="skip",
        marker={"symbol": "square", "size": 16, "color": colors},
        text=[f"  {name}  <b>{fmt(share, 'percent')}</b>" for name, share in zip(names, shares)],
        textfont={"size": 15, "color": TEXT},
    ))
    fig.update_xaxes(visible=False, range=[0, width], fixedrange=True)
    fig.update_yaxes(visible=False, range=[height, 0], fixedrange=True)
    _house(fig, height=height)
    return fig.update_layout(width=width, margin={"l": 0, "r": 0, "t": 0, "b": 0})


def size_columns(labels: list[str], units: list[float], top: str, minis: int, minis_total: float) -> go.Figure:
    """Bottle sizes as columns from smallest to largest, the first `minis` of them bracketed."""
    colors = [ACCENT if name == top else MINI if i < minis else NEUTRAL for i, name in enumerate(labels)]
    fig = go.Figure(go.Bar(
        x=labels, y=units, marker_color=colors, text=[short(u) for u in units],
        textposition="outside", cliponaxis=False, hovertemplate="%{x}: %{y:,.0f}<extra></extra>",
    ))
    highest = float(max(units))
    if minis:
        line = {"color": TEXT, "width": 1}
        y, tick = max(units[:minis]) + 0.13 * highest, 0.03 * highest
        left, right = -0.4, minis - 0.6
        for x0, x1, y0 in ((left, right, y), (left, left, y - tick), (right, right, y - tick)):
            fig.add_shape(type="line", x0=x0, x1=x1, y0=y0, y1=y, line=line)
        fig.add_annotation(x=(left + right) / 2, y=y, text=f"Minis together: <b>{short(minis_total)}</b>",
                           showarrow=False, yshift=13)
    fig.update_xaxes(type="category", title=None, tickfont={"color": TEXT, "size": 14, "family": FONT})
    fig.update_yaxes(visible=False, range=[0, 1.28 * highest])
    fig.update_layout(bargap=0.25)
    return _house(fig, height=380)


def balance(lost: float, gained: float, net_label: str) -> go.Figure:
    """Dollars lost (red, to the left) against dollars added (accent, to the right) on one scale."""
    # Two totals, not ranked items, so the bars are plain rectangles with a label at each end.
    fig = go.Figure(go.Scatter(
        x=[-lost, gained], y=[0, 0], mode="text", cliponaxis=False,
        text=[f" Shrinkers lost <br> <b>{short(-lost, money=True)}</b> ",
              f" Growers added <br> <b>+{short(gained, money=True)}</b> "],
        textposition=["middle left", "middle right"], hovertemplate="%{x:$,.0f}<extra></extra>",
    ))
    for end, color in ((-lost, NEGATIVE), (gained, ACCENT)):
        fig.add_shape(type="rect", x0=0, x1=end, y0=-0.4, y1=0.4, fillcolor=color, line_width=0)
    fig.add_vline(x=0, line={"color": TEXT, "width": 1})
    fig.add_annotation(x=0, y=0, yref="paper", yshift=-26, text=net_label, showarrow=False,
                       font={"size": 16})
    reach = 1.35 * max(lost, gained)
    fig.update_xaxes(visible=False, range=[-reach, reach])
    fig.update_yaxes(visible=False, range=[-0.5, 0.5])
    _house(fig, height=156)
    return fig.update_layout(margin={"l": 0, "r": 0, "t": 10, "b": 46})


def loss_table(df: pd.DataFrame, before: str, after: str) -> None:
    """Stores that lost revenue, with a red bar in each "$ lost" cell; the first row in bold.

    df: store_name, previous_revenue, revenue, lost (positive), pct_change, in the
    order to show. before, after: the two quarters' labels.
    """
    largest = df["lost"].max()
    cell = f"padding:0.45rem 0.75rem;border-bottom:1px solid {FAINT};"
    number = cell + "text-align:right;white-space:nowrap;"
    head = "font-weight:400;opacity:0.75;"
    header = (f'<th style="{cell}{head}text-align:left">Store</th>'
              f'<th style="{number}{head}">{before} revenue</th>'
              f'<th style="{number}{head}">{after} revenue</th>'
              f'<th style="{cell}{head}text-align:left">$ lost</th>'
              f'<th style="{number}{head}">% change</th>')
    rows = []
    for i, row in enumerate(df.itertuples()):
        bold = "font-weight:700;" if i == 0 else ""
        bar = (f'<div style="display:flex;align-items:center;gap:0.5rem">'
               f'<div style="width:{150 * row.lost / largest:.0f}px;height:0.9rem;background:{NEGATIVE}"></div>'
               f'<span style="{bold}">{fmt(row.lost, "cents")}</span></div>')
        rows.append(f'<tr><td style="{cell}{bold}">{escape(row.store_name)}</td>'
                    f'<td style="{number}">{fmt(row.previous_revenue, "cents")}</td>'
                    f'<td style="{number}">{fmt(row.revenue, "cents")}</td>'
                    f'<td style="{cell}">{bar}</td>'
                    f'<td style="{number}">{fmt(row.pct_change, "change")}</td></tr>')
    st.html('<table style="width:100%;border-collapse:collapse;font-size:0.9rem;'
            'font-variant-numeric:tabular-nums">'
            f'<thead><tr>{header}</tr></thead><tbody>{"".join(rows)}</tbody></table>')


def so_what(text: str) -> None:
    """One line under a chart or table: what to do about it."""
    st.markdown(f"**So what:** {text}".replace("$", "\\$"))


def trend_line(df: pd.DataFrame, date: str, value: str, kind: str = "money") -> go.Figure:
    """Change over time: one line in the accent color, the latest value labeled."""
    data = df.sort_values(date)
    d3 = _D3[_kind(kind, data[value].abs().max())]
    fig = px.line(data, x=date, y=value)
    fig.update_traces(
        line={"color": ACCENT, "width": 3},
        hovertemplate=f"%{{x}}: %{{y:{d3}}}<extra></extra>",
    )
    last = data.iloc[-1]
    fig.add_annotation(
        x=last[date], y=last[value], text=fmt(last[value], kind),
        showarrow=False, xanchor="left", xshift=8, font={"color": ACCENT, "size": 14},
    )
    fig.update_xaxes(title=None, showgrid=False)
    fig.update_yaxes(title=None, tickformat=d3, gridcolor="#ECEEF1")
    return _house(fig, height=320)


def show(fig: go.Figure, width: str = "stretch") -> None:
    """Put a chart on the page, full width (or its own, with "content"), without the toolbar."""
    st.plotly_chart(fig, width=width, config={"displayModeBar": False})


def table(df: pd.DataFrame, kinds: dict[str, str]) -> None:
    """A table of exact values, numbers written the house way, full width.

    kinds: the number kind of each numeric column, such as {"Share": "percent",
    "Revenue ($)": "money"}. Tables keep cents and two-decimal percents, since
    people come to a table to look up the exact figure.
    """
    exact = {"money": "dollar", "count": "localized", "percent": "percent"}
    config = {
        column: st.column_config.NumberColumn(format=exact[kind])
        for column, kind in kinds.items()
    }
    st.dataframe(df, width="stretch", hide_index=True, column_config=config)


def nothing_to_show(what: str = "these filters") -> None:
    """The note shown when a filter leaves no rows."""
    st.info(f"No data for {what}. Widen the filters to see results.")


def _house(fig: go.Figure, height: int) -> go.Figure:
    fig.update_layout(
        height=height,
        margin={"l": 0, "r": 60, "t": 10, "b": 0},
        # See-through, so the page's cream shows behind every chart.
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font={"color": TEXT, "size": 15, "family": FONT},
        showlegend=False,
    )
    return fig
