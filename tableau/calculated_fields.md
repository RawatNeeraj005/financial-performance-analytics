# Tableau calculated fields - Executive Financial Dashboard

Data source (Tableau logical layer, relationships not joins, so the two facts never fan out):

```
Sales (fact_sales) ──┬── Date (dim_date)       on order_date_key = date_key
                     ├── Product (dim_product)  on product_key
                     ├── Territory              on territory_key
                     └── Customer               on customer_key
Returns (fact_returns) related to Date / Product / Territory on the same keys
Forecast (vw_revenue_forecast) related to Date on month_start = full_date
```

Logic mirrors `sql/03_pnl_views.sql` and `powerbi/measures.dax`. Written for Tableau Desktop 2023.x+;
not executed in this repo. Expected sample values are at the end for checking a build.

## 1. Parameters

| Parameter | Type | Default | Range | Purpose |
|---|---|---|---|---|
| `p.Opex Fixed Monthly` | Float | 2500 | 0-20000 step 500 | Fixed opex per month (ASSUMPTION) |
| `p.Opex Variable %` | Float | 0.10 | 0-0.30 step 0.01 | Variable opex % of revenue (ASSUMPTION) |
| `p.Metric` | String list | Revenue | Revenue / Gross Profit / Operating Profit | Metric swap for trend + map |
| `p.Top N` | Integer | 10 | 5-25 | Product ranking |

## 2. P&L

```
// Gross Revenue
SUM([Gross Revenue])

// Returns Value
SUM([Return Value])

// Revenue   (net of returns - the headline KPI)
ZN([Gross Revenue]) - ZN([Returns Value])

// COGS   (returned goods assumed written off: COGS not reversed)
SUM([Cogs])

// Gross Profit
[Revenue] - [COGS]

// Gross Margin %
[Gross Profit] / [Revenue]

// Months In Scope   (distinct months with actuals in the view)
COUNTD(IF NOT ISNULL([Order Number]) THEN DATETRUNC('month', [Full Date]) END)

// Opex (Assumed)
[Months In Scope] * [p.Opex Fixed Monthly] + [Revenue] * [p.Opex Variable %]

// Operating Profit
[Gross Profit] - [Opex (Assumed)]

// Operating Margin %
[Operating Profit] / [Revenue]

// Return Rate (Value)
[Returns Value] / [Gross Revenue]
```

## 3. Time intelligence (anchored to the last sale date, not TODAY())

```
// Last Sale Date   (FIXED LOD over the whole data source)
{ FIXED : MAX(IF NOT ISNULL([Order Number]) THEN [Full Date] END) }

// Is Current YTD
YEAR([Full Date]) = YEAR([Last Sale Date]) AND [Full Date] <= [Last Sale Date]

// Is Prior YTD (like-for-like window)
YEAR([Full Date]) = YEAR([Last Sale Date]) - 1
AND [Full Date] <= DATEADD('year', -1, [Last Sale Date])

// Revenue CYTD
SUM(IF [Is Current YTD] THEN [Gross Revenue] END) - SUM(IF [Is Current YTD] THEN [Return Value] END)

// Revenue PYTD
SUM(IF [Is Prior YTD] THEN [Gross Revenue] END) - SUM(IF [Is Prior YTD] THEN [Return Value] END)

// Revenue YTD YoY %
([Revenue CYTD] - [Revenue PYTD]) / [Revenue PYTD]

// Revenue YoY % (table calc on a continuous month axis; compute using Table (across))
(ZN([Revenue]) - LOOKUP(ZN([Revenue]), -12)) / ABS(LOOKUP(ZN([Revenue]), -12))

// Revenue 3M Moving Average (table calc)
WINDOW_AVG([Revenue], -2, 0)

// Gross Margin YoY (pp)  (table calc)
([Gross Margin %] - LOOKUP([Gross Margin %], -12)) * 100
```

## 4. Forecast

```
// Forecast Revenue (from the SQL baseline - same numbers as Power BI)
SUM([Forecast Linear Trend])

// Forecast Band Lower / Upper
SUM([Trend Lower 95 Approx])
SUM([Trend Upper 95 Approx])

// Actual or Forecast (one continuous line)
IF [Full Date] <= [Last Sale Date] THEN [Revenue] ELSE [Forecast Revenue] END
// Dual-axis: actual (solid), forecast (dashed) with band as an area on the second axis.
```

Tableau's built-in exponential-smoothing forecast (Analytics pane) can be shown as a comparison, but
the SQL linear trend stays the reference so both BI tools report the same forecast number.

## 5. Product and region (LOD expressions)

```
// Product Revenue (FIXED - for ranking regardless of view granularity)
{ FIXED [Product Name] : SUM([Gross Revenue]) } - { FIXED [Product Name] : SUM([Return Value]) }

// Product GP Rank (table calc, compute using Product Name)
RANK_DENSE([Gross Profit], 'desc')

// Top N Product Filter
[Product GP Rank] <= [p.Top N]

// Category Revenue Mix %  (EXCLUDE category from the denominator)
[Revenue] / ATTR({ EXCLUDE [Category] : SUM([Gross Revenue]) - SUM([Return Value]) })

// Region vs Company Margin (pp)
([Gross Margin %]
 - ATTR({ FIXED : (SUM([Gross Revenue]) - SUM([Return Value]) - SUM([Cogs]))
                 / (SUM([Gross Revenue]) - SUM([Return Value])) })) * 100

// Cumulative Revenue Share (Pareto, table calc sorted by revenue desc)
RUNNING_SUM([Revenue]) / TOTAL([Revenue])

// ABC Class
IF RUNNING_SUM([Revenue]) / TOTAL([Revenue]) - [Revenue] / TOTAL([Revenue]) < 0.8 THEN "A"
ELSEIF RUNNING_SUM([Revenue]) / TOTAL([Revenue]) - [Revenue] / TOTAL([Revenue]) < 0.95 THEN "B"
ELSE "C" END

// Selected Metric (drives the trend and map with p.Metric)
CASE [p.Metric]
  WHEN "Revenue" THEN [Revenue]
  WHEN "Gross Profit" THEN [Gross Profit]
  WHEN "Operating Profit" THEN [Operating Profit]
END
```

Note on the relationship model: Returns are related, not joined, so `SUM([Return Value])` is
aggregated at its own grain and never multiplied by sales lines - the common double-counting error
when returns are joined to order lines on product + territory.

## 6. Expected values on the synthetic sample (from `python sql/run_all.py`)

| Field | Expected (sample) |
|---|---|
| Gross Revenue | 585,940.50 |
| Returns Value | 51,395.11 |
| Revenue | 534,545.39 |
| Gross Profit | 189,494.33 |
| Gross Margin % | 35.4% |
| Operating Profit (defaults) | 61,039.79 |
| Revenue YTD YoY % (gross, Jan-Jun 2017 vs 2016) | 33.0% |
| Forecast Jul 2017 (linear trend) | 26,451.09 |
