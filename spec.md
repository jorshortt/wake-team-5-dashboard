# Spec

## Stakeholder and decision

- **Reader:** Justin Martin, VP of Sales, Prairie States Spirits. Requested by Diana Park.
- **When and how it is used:** presented at the annual meeting on December 9 to Mr. Martin; the dashboard must be easy to understand and followable within the meeting's allotted time.
- **Decision:** which Iowa retailers to contact and where to prioritize sales for next year to develop a strong sales strategy accordingly. Because Prairie States Spirits is a wholesaler, he needs to see which retailers buy which products and how each contributes to the company's overall sales.

## Framed questions

**Time period (applies to all four questions):** every question has a time period filter with two choices, "Latest year" (the default) and "All available data".

1. Which 10 stores are our best buyers by total revenue in the selected period?
   - Follow-up: Which 10 stores are our best buyers by total units (bottles) in the selected period?
2. Which 5 vendors have the highest revenue in each county in the selected period?
   - Follow-up: For each vendor, what share of its revenue in each product category goes to each retail store, by county?
3. Which bottle size (mL) sells the most units in each county in the selected period?
4. Which 10 stores grew the most, and which 10 shrank the most, in revenue from one quarter to the next, shown as a percentage change?
   - Follow-up: By how many dollars did each of those stores change from the previous quarter?
   - Quarter comparison rule: each quarter is compared with the quarter before it. In the "Latest year" period, Q1 is compared with the previous year's Q4, so the year shows four comparisons.

## Metric definitions

**Time periods.** "Latest year" is the last four complete quarters, currently Q4 2025 to Q3 2026 (2025-10-01 to 2026-09-30). The partial quarter at the end of the data (October 2026) is excluded. "All available data" is 2023-01-02 to the last complete quarter. **Returns** (lines with negative dollars and bottles) stay in as negatives, so every figure is net.

| Metric | Formula | Granularity (one row per) | Filters | Source |
|---|---|---|---|---|
| Revenue | SUM(sale_dollars), net of returns | store | selected period; selected county (default all) | sales.sale_dollars, sales.store_no, sales.ordered_on; store.store_name |
| Units | SUM(bottles_sold), net of returns | store | selected period; selected county (default all) | sales.bottles_sold, sales.store_no, sales.ordered_on; store.store_name |
| Vendor revenue by county | SUM(sale_dollars); keep the 5 highest per county | county and vendor | selected period | sales.sale_dollars, sales.vendor_number; vendor.vendor_name; store.county_fips; county.county_name |
| Category share at store | store revenue in a vendor's category / total revenue of that vendor's category in the same county, grouping categories by category_code and displaying category_name | county, vendor, category code and store | selected period; lines with no category code shown as "Uncategorized" | sales.sale_dollars, sales.vendor_number, sales.category_code, sales.store_no; category.category_code, category.category_name; store.county_fips |
| Bottle size units | SUM(bottles_sold) | county and bottle size (mL) | selected period | sales.bottles_sold, sales.bottle_volume_ml; store.county_fips; county.county_name |
| Quarterly store revenue | SUM(sale_dollars) | store and calendar quarter | complete quarters only; Q1 is compared with the previous year's Q4 | sales.sale_dollars, sales.ordered_on, sales.store_no |
| Quarter-over-quarter percent change | (this quarter revenue - previous quarter revenue) / previous quarter revenue | store and quarter | previous quarter revenue must be at least $5,000 to be ranked; selected county (default all) | derived from Quarterly store revenue |
| Quarter-over-quarter dollar change | this quarter revenue - previous quarter revenue | store and quarter | same as above | derived from Quarterly store revenue |

## Data sources

All confirmed by read-only queries. Database `prairie_spirits`, schema `public`. Every sales line joins to a store, vendor and county; 26 lines have no category.

- **sales** (one row per product line on one invoice): ordered_on, store_no, vendor_number, category_code, bottle_volume_ml, bottles_sold, sale_dollars
- **store**: store_no, store_name, county_fips
- **county**: county_fips, county_name
- **vendor**: vendor_number, vendor_name
- **category**: category_code, category_name

Data covers 2023-01-02 to 2026-10-30: 2,613 stores, 333 vendors, 99 counties, 48 categories.

## Screens and interactions

Every screen has the time period filter: "Latest year" (default) or "All available data".

### Screen 1: Best buyers (question 1)
- **Shows:** the top 10 stores by revenue, and the top 10 stores by units (the follow-up).
- **Filters:** time period; county (all counties by default). With a county selected, the top 10 are the top 10 stores within that county.

### Screen 2: Vendors and category shares (question 2)
- **Shows:** the top 5 vendors by revenue in the selected county, and for a selected vendor, the share of each product category that goes to each store in that county (the follow-up).
- **Filters:** time period; county (required, one county at a time, no "all counties" option; defaults to Polk, the county with the most revenue); vendor (defaults to the top vendor in the selected county).

### Screen 3: Bottle sizes (question 3)
- **Shows:** units sold by bottle size (mL) in the selected county, ranked, with the top-selling size highlighted.
- **Filters:** time period; county (required, one county at a time, defaults to Polk).

### Screen 4: Growth and shrinkage (question 4)
- **Shows:** the top 10 stores that grew the most and the top 10 that shrank the most, as a percentage change in revenue from the previous quarter, with the dollar change beside each (the follow-up).
- **Filters:** time period (decides which quarters appear in the picker: "Latest year" lists Q4 2025 to Q3 2026; "All available data" lists every complete quarter since Q1 2023); quarter picker (one quarter at a time, defaults to the most recent complete quarter, Q3 2026); county (all counties by default).
- **Small-store rule:** only stores with at least $5,000 of revenue in the previous quarter are ranked. Smaller stores still appear on the other screens.

## Acceptance criteria

All values below are for "Latest year" (2025-10-01 to 2026-09-30), net of returns, unless stated.

- **AC-1** (question 1): Given Latest year and all counties, when Screen 1 loads, then the top store by revenue is HY-VEE #3 / BDI / DES MOINES (Polk) at $13,435,462.77, followed by CENTRAL CITY 2 at $12,993,439.99 and ANOTHER ROUND / DEWITT (Clinton) at $6,319,475.04.
- **AC-2** (question 1): Given Latest year and all counties, when Screen 1 loads, then the top stores by units are HY-VEE #3 / BDI / DES MOINES at 695,287 bottles, CENTRAL CITY 2 at 656,620, and HY-VEE WINE AND SPIRITS #1 (1281) / IOWA CITY at 388,164.
- **AC-3** (question 1): Given Latest year, when the county filter is set to Polk, then both lists show only Polk stores, and the top two by revenue are HY-VEE #3 / BDI / DES MOINES and CENTRAL CITY 2.
- **AC-4** (question 1): Given any period and county, when Screen 1 loads, then each store's revenue and units equal an independent SQL total of sale_dollars and bottles_sold for that store, with returns counted as negatives.
- **AC-5** (question 2): Given Latest year, when Screen 2 loads, then the county defaults to Polk and the top 5 vendors by revenue are DIAGEO AMERICAS $19,789,950.42, SAZERAC COMPANY INC $16,271,590.58, FIFTH GENERATION DISTILLED SPIRITS, INC. $7,384,110.02, PERNOD RICARD USA $6,516,936.66, and JIM BEAM BRANDS $6,146,462.00.
- **AC-6** (question 2): Given Screen 2 with Polk selected, when the page loads, then the vendor defaults to DIAGEO AMERICAS, and for each of its categories the store shares add up to 100% across the Polk stores.
- **AC-7** (question 2): Given Screen 2, when no county is selected, then no vendor list is shown and the page asks for a county; there is no "all counties" option.
- **AC-8** (question 3): Given Latest year and Polk selected, when Screen 3 loads, then the top-selling bottle size is 750 mL at 2,153,874 units, followed by 1000 mL at 1,049,799 and 100 mL at 985,258.
- **AC-9** (question 4): Given Latest year, all counties and the quarter Q3 2026, when Screen 4 loads, then the top grower is NEWTON QUICKSTOP / NEWTON at +539.3% ($5,287.16 to $33,799.13, +$28,511.97), and the top shrinker is HY-VEE FAST AND FRESH #5 (7584) / URBANDALE at -99.4% ($20,536.10 to $124.50, -$20,411.60).
- **AC-10** (question 4): Given Q3 2026 and all counties, when Screen 4 loads, then 1,892 stores are eligible for ranking, and no store with less than $5,000 of revenue in Q2 2026 appears in either list.
- **AC-11** (question 4): Given Latest year, when the quarter picker opens, then it lists Q4 2025, Q1 2026, Q2 2026 and Q3 2026, and Q4 2025 is compared with Q3 2025.
- **AC-13** (question 2): Given Latest year, Polk and the vendor DIAGEO AMERICAS, when Screen 2 loads, then its top category is CANADIAN WHISKIES at $5,203,003.44, and the stores' shares of it are HY-VEE #3 / BDI / DES MOINES 19.76% ($1,028,350.02), CENTRAL CITY 2 13.23% ($688,611.74), and HY-VEE FOOD STORE / URBANDALE 5.36% ($278,926.68).
- **AC-12** (all questions): Given Latest year, when any screen loads, then no sales dated after 2026-09-30 are counted; given All available data, then sales from 2023-01-02 onward are included and October 2026 is still excluded.

## Out of scope

- No forecasting or sales targets for next year.
- No profit or margin figures. The dashboard reports sales dollars and bottles only. (The database has cost and retail price per bottle, so an estimated gross margin could be a later addition.)
- No store contact details. Stores are identified by name and county.
- No data before January 2023 or after September 2026.
- No exporting to Excel or PDF.
- No box for viewers to type SQL.
- No competitor or market-share data. The dashboard covers Prairie States Spirits' own sales only.
