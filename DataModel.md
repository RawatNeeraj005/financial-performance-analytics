# Data Model

Built by `sql/02_star_schema.sql`; exported to `data/output/gold/` by `sql/run_all.py`.

## Design

Two fact tables at different grains sharing conformed dimensions (a "galaxy" / fact-constellation
star schema):

```mermaid
erDiagram
    dim_date ||--o{ fact_sales : order_date_key
    dim_product ||--o{ fact_sales : product_key
    dim_territory ||--o{ fact_sales : territory_key
    dim_customer ||--o{ fact_sales : customer_key
    dim_date ||--o{ fact_returns : return_date_key
    dim_product ||--o{ fact_returns : product_key
    dim_territory ||--o{ fact_returns : territory_key
    dim_date ||--o{ forecast : month_start
```

**Why returns are a separate fact.** The source records returns by date x territory x product, with no
order number. Joining them to order lines on product + territory would multiply each return by the
number of matching sales lines. Keeping them as their own fact, linked only through shared dimensions,
makes `Revenue = Gross Revenue - Returns` correct at any level of the shared dimensions (date, product,
territory). It is *not* meaningful by customer, which the model makes visible: Customer does not filter Returns.

## Tables

| Table | Grain | Key | Rows (sample) | Notes |
|---|---|---|---|---|
| `fact_sales` | Order line | order_number + order_line_item | 463 | qty, list price/cost, gross revenue, COGS, gross profit, stock age |
| `fact_returns` | Return date x territory x product | (none - event rows) | 41 | qty, return value at list price, return cost |
| `dim_date` | Day | `date_key` (yyyymmdd) | 1,096 | year, quarter, month, month_seq, year_month, month_start, weekend flag |
| `dim_product` | Product | `product_key` | 26 (25 + unknown) | flattened category > subcategory > product, list margin |
| `dim_territory` | Sales territory | `territory_key` | 11 (10 + unknown) | continent > country > region |
| `dim_customer` | Customer | `customer_key` | 151 (150 + unknown) | demographics only (income band, age band, education, occupation) |
| `vw_revenue_forecast` | Month | `month_start` | 6 | MA3, linear trend, trend x seasonal, approx 95% band |
| `cfg_assumptions` | Assumption | `name` | 3 | opex fixed, opex variable %, restocking flag |

## Key decisions

- **Surrogate keys.** The source integer keys are already meaningless surrogates and stable, so they are
  reused. Each dimension has a `-1` "Unknown" member; facts map orphans to it rather than dropping rows,
  and the DQ checks report the count.
- **Snowflake flattened.** Products / subcategories / categories are denormalised into `dim_product`
  for a simple star and a natural hierarchy in both BI tools.
- **PII minimised at silver.** Names, e-mail, prefix and exact birth date never leave staging;
  `dim_customer` keeps bands only.
- **Pricing assumption.** The dataset has current list price and cost per product only, so revenue and
  COGS are quantity x list values. No discounts or historical price changes are modelled.
- **Partial final year.** Actuals end 2017-06-30. Annual YoY is shown only for complete years;
  YTD comparisons use the same Jan 1 - last-sale-day window in each year.
- **Integer date key** (yyyymmdd) for joins, real date column (`full_date`) marked as the date table
  in Power BI for time intelligence.

## Hierarchies

| Dimension | Hierarchy |
|---|---|
| Date | Year > Quarter > Month (year_month) > Date |
| Product | Category > Subcategory > Model > Product |
| Territory | Continent > Country > Region |

## Power BI model settings

| Setting | Value |
|---|---|
| Storage | Import (CSV); Direct Lake if gold tables are in a Fabric Lakehouse |
| Date table | `'Date'` marked on `full_date`; `DateWithSales` calculated column for like-for-like time intelligence |
| Relationships | All single-direction, many-to-one (see [powerbi/tmdl/relationships.tmdl](powerbi/tmdl/relationships.tmdl)) |
| Hidden | All keys and raw numeric fact columns; users see measures only |
| Sort by | month_name by month, year_month by month_seq |
| Display folders | P&L, Volume, Time intelligence, Forecast, Product & Region |
| What-if | `Opex Fixed Monthly`, `Opex Variable %`; `Assumptions[Returned Goods Restocked]` |
| Counting | `DISTINCTCOUNTNOBLANK` for orders and customers so a blank key never counts as one |

## Expected KPI values on the synthetic sample

Produced by `python sql/run_all.py` (seed 7). Use these to check a Power BI or Tableau build against the
sample; they are not AdventureWorks results.

| KPI | Value |
|---|---|
| Gross Revenue | 585,940.50 |
| Returns | 51,395.11 |
| Revenue (net) | 534,545.39 |
| Gross Profit / Margin | 189,494.33 / 35.4% |
| Operating Profit / Margin (default opex assumption) | 61,039.79 / 11.4% |
| Bikes share of revenue | 98.3% |
| ABC: products making the first 80% of revenue | 8 of 24 sold products |
| Linear-trend forecast, Jul-2017 | 26,451.09 (approx 95% band 19,343.82 - 33,558.36) |
