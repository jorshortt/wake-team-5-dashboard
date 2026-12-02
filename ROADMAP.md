# Roadmap

Phases in critical-path order: each one needs the one before it. Every task
is a GitHub Issue small enough to finish in one fresh session, with its
acceptance criteria and the tests that prove it.

| Phase | Goal | Issues |
|---|---|---|
| 1. Data connection | The app reads the team's database, locally and on Community Cloud | |
| 2. Data layer | Every metric in the spec has a tested function in `dashboard/metrics.py` | |
| 3. Views | Each stakeholder question has a screen section that answers it, built as `design.md` draws it | |
| 4. Filters | The interactions the spec lists work, and the numbers still reconcile | |
| 5. Polish and deploy | The app follows every rule in `design.md`; `mockup.py` is gone; the live app link is in the README | |
| 6. Make it yours | The team makes the dashboard its own, starting from a cover page; every test still passes. | |

## Critical path

<Which Issues block which; filled in from the spec.>

---

## Dashboard review

When the dashboard is finished, a Pitch Lead (or the Pitch Lead side-quest holder) runs the final review. Each fix
becomes a GitHub Issue labeled `phase-1` through `phase-6`, for the phase it
belongs to, and each review adds one line below.

<Filled in by /dashkit:review-dashboard: one line per review, "- YYYY-MM-DD: fixes in #n, #n".>

---

## Task draft

| # | Phase | Task | AC IDs | Tests that prove it | Depends on | Assignee |
|---|---|---|---|---|---|---|
| T1 | 1 | Connect the app to `prairie_spirits` locally | none (task criteria) | none new; suite stays green | none | seanj2508 |
| T2 | 1 | Deploy hello-world to Community Cloud | none (task criteria) | none new; suite stays green | T1 | seanj2508 |
| T3 | 2 | Date rules plus store revenue and units | AC-1, 2, 4, 12 | `test_ac1`, `test_ac2`, `test_ac4_revenue_units_reconcile`, `test_ac12_period_bounds` | T1 | seanj2508 |
| T4 | 2 | Top 5 vendors per county | AC-5 | `test_ac5_top5_vendors_polk` | T3 | allea26 |
| T5 | 2 | Category share by store (grouped by category code) | AC-6, 13 | `test_ac6_shares_sum_to_100`, `test_ac13_diageo_canadian_whiskies` | T4; Alicia's OK on #10 | seanj2508 |
| T6 | 2 | Units by bottle size per county | AC-8 | `test_ac8_polk_bottle_sizes` | T3 | allea26 |
| T7 | 2 | Quarterly store revenue, percent and dollar change, quarter list | AC-9, 10, 11 | `test_ac9_top_grower_shrinker`, `test_ac10_eligible_stores`, `test_ac11_quarters_latest_year` | T3 | seanj2508 |
| T8 | 3 | Screen 1 Best buyers, plus page navigation | AC-1, 2 | `test_ac1_screen`, `test_ac2_screen` | T3; design merged | strout2003 |
| T9 | 3 | Screen 2 Vendors and category shares | AC-5, 6, 13 | `test_ac5_screen`, `test_ac6_screen`, `test_ac13_screen` | T4, T5, T8 | strout2003 |
| T10 | 3 | Screen 3 Bottle sizes | AC-8 | `test_ac8_screen` | T6, T8 | jorshortt |
| T11 | 3 | Screen 4 Growth and shrinkage | AC-9, 10 | `test_ac9_screen`, `test_ac10_screen` | T7, T8 | strout2003 |
| T12 | 4 | Time period toggle on all screens | AC-12 | `test_ac12_toggle_all_screens` | T8-T11 | allea26 |
| T13 | 4 | County filter on Screens 1 and 4 (all counties by default) | AC-3 | `test_ac3_polk_filter` | T12 | jorshortt |
| T14 | 4 | Required county and vendor pickers on Screens 2 and 3 | AC-7 | `test_ac7_no_county_prompt` | T12 | allea26 |
| T15 | 4 | Quarter picker on Screen 4 | AC-11 | `test_ac11_picker_latest_year` | T12 | jorshortt |
| T16 | 5 | Style-rule pass against `design.md` | none (task criteria) | none new; suite stays green | T13-T15 | jorshortt |
| T17 | 5 | Remove `mockup.py`, add the live link to the README, final deploy | none (task criteria) | none new; suite stays green | T16 | strout2003 |
| T18 | 6 | Make it yours | none (task criteria) | any new number gets a reconciliation test | T17 | strout2003 |
