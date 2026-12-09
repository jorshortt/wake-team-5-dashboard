# Design

How the dashboard looks: each screen as drawn, and the style rules every
chart follows. `/dashkit:design` draws the screens from `spec.md`;
`/dashkit:review-dashboard` checks the finished app against this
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

### Cover

```
+-- Sidebar ------+  [ Logo ]                          +-- Stakeholder brief ------------+
| (bottle mark)   |  Database: prairie_spirits         | From: Diana Park                |
| Cover           |                                    | The email, word for word,       |
| 1. Best buyers  |  Six of our ten best buyers        | read from briefs/               |
| 2. Vendors      |  bought less. Call them first.     |   stakeholder-email.md          |
| 3. Bottle sizes |  Caption: 14.6% of revenue, the    |                                 |
| 4. Growth ...   |    the period, net of returns      |                                 |
| (no filters)    |  -> See the ten stores (Screen 1)  |                                 |
+-----------------+                                    +---------------------------------+
```

The big line counts the latest year's top 10 stores that bought less than the
year before. The caption has their combined drop, Screen 1's top-10 share, and
its store count, all counties. The logo is `assets/logo.png`; its bottle
(`assets/logo-bottle.png`) sits at the top of the sidebar on every screen.

### Added in Make it yours

| Screen | Added | Where |
|---|---|---|
| 1. Best buyers | Top 10 stores, this year vs last year | In place of the revenue bars, which move to an appendix at the bottom. "All available data" has no last year, so it shows the revenue bars and a line saying why |
| 2. Vendors | 100 squares: the top three stores' share of the category | Above the store share bars |
| 3. Bottle sizes | Columns in size order, minis added up | Below the ranked bars |
| 4. Growth and shrinkage | Dollars lost vs dollars added, all ranked stores | In the opening takeaway, and as a chart under the headline numbers |
| 4. Growth and shrinkage | The listed shrinkers by dollars lost, and a "So what" line | After the shrinkers chart |

The drawings below show each screen as first built.

### Screen 1: Best buyers

```
+-- Sidebar ------+  Takeaway: HY-VEE #3 / BDI / DES MOINES is our best buyer at $13.4M
| Time period     |
|  (o) Latest year|  [ Top store revenue ] [ Top 10 share of revenue ] [ Stores in selection ]
|  ( ) All data   |  [ $13,435,463       ] [ 31.2%                   ] [ 2,613              ]
| County          |  [ vs top-10 average ] [ vs prior year           ] [ vs all stores      ]
|  [ All       v ]|
+-----------------+  Headline: Ten stores bought $X of our revenue
                     Caption: Revenue (net of returns), <period>, <county>
                     Q1: Which 10 stores are our best buyers by total revenue?
                     Chart: horizontal ranked bars, largest at top (store name, $)

                     Headline: The top 10 stores bought X bottles
                     Caption: Units (bottles, net of returns), <period>, <county>
                     Q1 follow-up: Which 10 stores are our best buyers by units?
                     Chart: horizontal ranked bars, largest at top (store name, bottles)
```

### Screen 2: Vendors and category shares

```
+-- Sidebar ------+  Takeaway: In Polk, DIAGEO AMERICAS leads vendors with $19,789,950
| Time period     |
|  (o) Latest year|  [ Top vendor revenue ] [ Top 5 share of county ] [ Vendor revenue in county ] [ Top category share  ]
|  ( ) All data   |  [ $19,789,950        ] [ 57.3%                 ] [ $19,789,950             ] [ 26.3%               ]
| County (one)    |  [ vs 5-vendor avg    ] [ vs prior year's share ] [ $ and % vs prior year   ] [ vs average category ]
|  [ Polk      v ]|
| Vendor          |  Headline: Five vendors earn $X in Polk
|  [ DIAGEO    v ]|  Caption: Revenue (net of returns), <period>, <county>
| Category        |  Q2: Which 5 vendors have the highest revenue in each county?
|  [ CANADIAN  v ]|  Chart: horizontal ranked bars, largest at top (vendor name, $)
+-----------------+
                     Headline: Three stores take 38.4% of DIAGEO AMERICAS' Canadian whiskies in Polk
                     Caption: Share of the vendor's category revenue in <county>, <period>
                     Q2 follow-up: For each vendor, what share of its revenue in each
                       category goes to each store?
                     Chart: horizontal percent bars of the top 10 stores for the chosen
                       category, plus a table of exact values listing every store
                       that bought it (store, share, $; the shares sum to 100%)
                     No county chosen: a note asks for a county (no all-counties option)
```

### Screen 3: Bottle sizes

```
+-- Sidebar ------+  Takeaway: 750 mL is the best-selling bottle size in Polk
| Time period     |
|  (o) Latest year|  [ Top size units ] [ Top size share of units ] [ Top size lead over #2 ]
|  ( ) All data   |  [ 2,153,874      ] [ 5X.X%                   ] [ +1,104,075            ]
| County (one)    |  [ vs 2nd place   ] [ vs prior year           ] [ vs 2nd place          ]
|  [ Polk      v ]|
+-----------------+  Headline: 750 mL sells 2.2M bottles, twice any other size
                     Caption: Units (bottles), <period>, <county>
                     Q3: Which bottle size (mL) sells the most units in each county?
                     Chart: horizontal ranked bars, largest at top, top size in the
                       accent color, others gray (size in mL, bottles)
```

### Screen 4: Growth and shrinkage

```
+-- Sidebar ------+  Takeaway: Newton Quickstop grew most in Q3 2026; Hy-Vee Fast and Fresh #5 fell most
| Time period     |
|  (o) Latest year|  [ Stores ranked ] [ Top grower % change ] [ Top shrinker % change ]
|  ( ) All data   |  [ 1,904         ] [ +539.3%             ] [ -99.4%                ]
| Quarter         |  [ of all stores ] [ vs prior quarter    ] [ vs prior quarter      ]
|  [ Q3 2026   v ]|
| County          |  Headline: Ten stores grew by up to +539.3% in Q3 2026
|  [ All       v ]|  Caption: Revenue % change vs the previous quarter, <county>,
+-----------------+    stores with $5,000+ in the previous quarter
                     Q4: Which 10 stores grew the most?
                     Chart: horizontal ranked bars, accent color (store, % change)

                     Headline: Ten stores shrank by up to -99.4% in Q3 2026
                     Q4: Which 10 stores shrank the most?
                     Chart: horizontal ranked bars, red (store, % change)

                     Headline: Growers added $X, shrinkers lost $Y
                     Q4 follow-up: By how many dollars did each store change?
                     Table: store, % change, $ change (growers and shrinkers)
```

---

## Make it yours

We gave the dashboard our own logo, with a font to match. We also changed the
colors to cream and lavender to give it a more tasteful, "winery" kind of feel.
We shortened the numbers so they're easy to read: instead of all the extra
digits, it just reads "$13.4M". We also wanted to emphasize the underlying point
on the cover, so we added the logo and titled it with who Mr. Martin should
contact.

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
| Exact values someone will look up | A table | `charts.table` |
| Each store this year against last year | Paired thin bars, last year on top | `charts.year_pairs` |
| The top three's share of a whole | 100 squares, with the ranked bars below | `charts.waffle` |
| Bottle sizes in size order | Columns, smallest to largest, minis bracketed | `charts.size_columns` |
| Dollars lost against dollars added | Two bars meeting at zero | `charts.balance` |
| Dollars lost per store | A table with a red bar in the cell | `charts.loss_table` |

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
- Store, vendor, and category names read like book titles (`charts.name_title`): "Hy-Vee Fast and
  Fresh #5 (7584) / Urbandale". Small words stay lowercase and abbreviations
  (BDI, USA, LLC) keep their capitals.

### Numbers

- Money in whole dollars ($1,234), with cents under $10 ($5.65); counts
  with separators (1,234); percentages to one decimal (12.3%).
- On charts and in headlines, dollars and counts are abbreviated to save space: $13.4M, 695k
  (`charts.short`). Hovering shows the exact figure. Headline numbers,
  tables, and the headline above Screen 4's table keep the full number.
- A change under 0.1% reads "+<0.1%", in gray.
- Tables of exact values keep cents ($1,028,350.02) and two-decimal
  percents (19.76%): people come to a table to look up the exact figure.
- Bars start at zero.

### Color

- The colors come from the logo. One accent color, the bottle's navy, for
  what the headline is about; neutral lavender-gray for everything else; red
  only for a loss or a miss.
- The page is a warm cream, like a bottle label, and shows behind every chart.
  The sidebar is a soft lavender from the pour. The stakeholder brief and the
  filter boxes are white.
- The pour's plum marks links, controls, and the cover's call to action. It
  stays off the charts, where it could be mistaken for the red of a loss.
- Lighter steps of the navy mark a second and third item beside the accent.
  Soft orange marks the minis (200 mL or less) on Screen 3, and nothing else.
- A category keeps the same color on every chart.
- Color never carries a meaning alone: the headline or a label says it too.
- Nothing decorative: no 3-D, no background images, gridlines only where
  reading a value needs them.

### Fonts

- Playfair Display, the logo's lettering, for titles only: page titles,
  headlines, and the cover's big line, with every digit the same height.
- The plain sans serif for everything else: headline numbers, chart labels,
  captions, filters, and tables.

### When there is nothing to show

- A filter that leaves no rows shows a short note (`charts.nothing_to_show`)
  in place of an error or an empty chart.
