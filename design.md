# Design

How the dashboard looks: each screen as drawn, and the style rules every
chart follows. `/dashkit:design` draws the screens from `spec.md` and builds
`mockup.py`; `/dashkit:review-dashboard` checks the finished app against this
file. The rules live in code in `dashboard/charts.py` and
`.streamlit/config.toml`; change a rule here and there together. Once the
dashboard is finished, the team makes the look its own in Make it yours
(`/dashkit:make-it-yours`).

---

## Screens

### Chart choices

| Screen | Framed question | Chart | Why | Headline tiles (each against a comparison) |
|---|---|---|---|---|
| 1. Best buyers | Q1: top 10 stores by revenue | Horizontal ranked bars, largest at top | Ranking items by size | Top store's revenue vs. the top-10 average; top 10's share of total revenue vs. prior year; stores in selection |
| 1. Best buyers | Q1 follow-up: top 10 stores by units | Second horizontal ranked bars, same screen | Ranking by size, in bottles | Top store's units vs. the top-10 average |
| 2. Vendors | Q2: top 5 vendors by revenue in a county | Horizontal ranked bars | Ranking by size | Top vendor's revenue vs. the 5-vendor average; top 5's share of the county's revenue vs. prior year |
| 2. Vendors | Q2 follow-up: each category's share going to each store | Percent bars for one category at a time (category dropdown, defaults to the vendor's top category), with a table for exact values | Shares of a whole: store shares of a category sum to 100% | Vendor's revenue in the county; its top category's share vs. its average |
| 3. Bottle sizes | Q3: bottle size that sells the most units in a county | Horizontal ranked bars, top size in the accent color | Ranking by size, top highlighted | Top size's units vs. second place; top size's share of county units |
| 4. Growth and shrinkage | Q4: top 10 growers and top 10 shrinkers (% change) | Two horizontal ranked bar charts, growers in the accent color, shrinkers in red | Ranking by size; red for a loss | Stores eligible for ranking; top grower's % change; top shrinker's % change |
| 4. Growth and shrinkage | Q4 follow-up: dollar change per store | Table beside the bars (store, % change, dollar change) | Exact values someone will look up | Net dollar change across the listed stores |

<Text wireframes, one per screen, go below this table. Drawn with `/dashkit:design`.>

---

## Make it yours

<What your team made its own, and why, in a few sentences, in your own words. Written at the end of /dashkit:make-it-yours.>

---

## Style rules

These are the house style. Until Make it yours, change a rule only for a
reason the stakeholder gives; in Make it yours the look is the team's to
change, with this file updated in the same commit.

### Page

- Each screen opens with one sentence stating the main takeaway, then a row
  of three or four headline numbers (`charts.kpi_row`), each shown against a
  comparison: last year, a target, or the average.
- Then one section per framed question, in the order the stakeholder's
  decision needs them.
- Filters sit in the sidebar and apply to the whole screen. Their defaults
  show the most recent complete period.
- The cover page, where the app opens, is the exception to the rules above:
  it shows the database's name and the stakeholder brief, word for word, and
  needs no takeaway, headline numbers, or filters. How it looks is the
  team's, from Make it yours.

### Choosing a chart

| The question compares | Chart | Helper |
|---|---|---|
| Items ranked by size | Horizontal bars, largest at the top | `charts.ranked_bar` |
| Change over time | A line | `charts.trend_line` |
| Shares of a whole (up to five parts) | Horizontal bars of percentages, not a pie | `charts.ranked_bar(kind="percent")` |
| Exact values someone will look up | A table | `st.dataframe` |

Anything else (a distribution, two measures against each other): agree on
the chart with the team before building it, and add a row here.

### Words

- Every section's headline states its takeaway with the number, computed
  from the data: "The South earns 35% of sales", not "Sales by region"
  (`charts.headline`).
- Under the headline, one caption: the metric, its period, and its filters,
  as `spec.md` defines them.
- Labels in plain words, never column names: "Revenue", not
  `total_revenue`. Sentence case.

### Numbers

- Money in whole dollars ($1,234), with cents under $10 ($5.65); counts
  with separators (1,234); percentages to one decimal (12.3%).
- Bars start at zero.

### Color

- One accent color for what the headline is about; neutral gray for
  everything else; red only for a loss or a miss.
- A category keeps the same color on every chart.
- Color never carries a meaning alone: the headline or a label says it too.
- Nothing decorative: no 3-D, no background images, gridlines only where
  reading a value needs them.

### When there is nothing to show

- A filter that leaves no rows shows a short note (`charts.nothing_to_show`)
  in place of an error or an empty chart.
