# Roadmap

Phases in critical-path order: each one needs the one before it. Every task
is a GitHub Issue small enough to finish in one fresh session, with its
acceptance criteria and the tests that prove it.

| Phase | Goal | Issues |
|---|---|---|
| 1. Data connection | The app reads the team's database, locally and on Community Cloud | #11, #12 |
| 2. Data layer | Every metric in the spec has a tested function in `dashboard/metrics.py` | #13, #14, #16, #17, #18 |
| 3. Views | Each stakeholder question has a screen section that answers it, built as `design.md` draws it | #19, #20, #21, #22 |
| 4. Filters | The interactions the spec lists work, and the numbers still reconcile | #23, #24, #25, #26 |
| 5. Polish and deploy | The app follows every rule in `design.md`; `mockup.py` is gone; the live app link is in the README | #27, #28 |
| 6. Make it yours | The team makes the dashboard its own, starting from a cover page; every test still passes. | #29 |

## Critical path

Each line is an Issue that must merge before the next can start. The design must also be merged to `main` before Screen 1 (#19).

- Connection first: #11 → #12 (hello-world deploy), and #11 → #13 (store revenue and units).
- Data layer, all after #13: #14 (top vendors) → #16 (category share); #17 (bottle sizes); #18 (quarterly change). These three branches can run in parallel.
- Views: #19 (Screen 1 and page navigation) comes first, then #20 (needs #14, #16), #21 (needs #17) and #22 (needs #18).
- Filters: #23 (time period) needs all four screens (#19-#22); then #24, #25 and #26 can run in parallel.
- Finish: #24, #25, #26 → #27 (style pass) → #28 (remove `mockup.py`, live link) → #29 (Make it yours).

---

## Dashboard review

When the dashboard is finished, a Pitch Lead (or the Pitch Lead side-quest holder) runs the final review. Each fix
becomes a GitHub Issue labeled `phase-1` through `phase-6`, for the phase it
belongs to, and each review adds one line below.

<Filled in by /dashkit:review-dashboard: one line per review, "- YYYY-MM-DD: fixes in #n, #n".>
