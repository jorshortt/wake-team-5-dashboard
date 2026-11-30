# Spec

## Stakeholder and decision

- **Reader:** Justin Martin, VP of Sales, Prairie States Spirits. Requested by Diana Park.
- **When and how it is used:** presented at the annual meeting on December 9. Mr. Martin has a very busy schedule, so the dashboard must be easy to understand and followable within the meeting's allotted time.
- **Decision:** which Iowa retailers to contact and where to prioritize sales next year. Because Prairie States Spirits is a wholesaler, he needs to see which retailers buy which products and how each contributes to the company's overall sales.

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
| Category share at store | store revenue in a vendor's category / total revenue of that vendor's category in the same county | county, vendor, category and store | selected period; lines with no category shown as "Uncategorized" | sales.sale_dollars, sales.vendor_number, sales.category_code, sales.store_no; category.category_name; store.county_fips |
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

## Out of scope
