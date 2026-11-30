# Dashboard Design

Executive dashboards in Power BI and Tableau over the same SQL layer. Wireframes are ASCII because the
dashboards cannot be rendered here; see [screenshots/README.md](screenshots/README.md) for what to capture.

## Principles

- **Answer in five seconds:** top row = Revenue, Gross Profit, Gross Margin %, Operating Profit,
  Forecast Full Year - each with YoY or vs-forecast context.
- **Like-for-like by default:** YTD compares Jan 1 to the last sale date in both years; no partial-year
  vs full-year comparisons anywhere.
- **Assumptions are visible:** the Operating Profit card carries an "assumed opex" label and the opex
  sliders sit on the same page.
- **Colour:** one brand colour for actuals, a lighter tint (dashed) for forecast, red/blue diverging only
  for variance; values always labelled.
- **Layout:** 16:9, 1280 x 720, slicers (Year, Continent, Category) in a top bar, synced across pages.

## Power BI report

### Page 1 - Executive Summary

```
+------------------------------------------------------------------------------------+
| Year [2017 v]  Continent [All v]  Category [All v]            Data through 30 Jun 2017 |
+-----------+-------------+---------------+------------------+------------------------+
| Revenue   | Gross Profit| Gross Margin %| Operating Profit | Forecast Full Year     |
| YTD + YoY | YTD + YoY   | + pp vs PY    | (assumed opex)   | actual YTD + forecast  |
+-----------+-------------+---------------+------------------+------------------------+
| Revenue: actual (solid) + 3M avg + forecast (dashed) with 95% band, monthly        |
+--------------------------------------+---------------------------------------------+
| Revenue by continent > country       | Revenue & GP by category (bar + margin line)  |
| (filled map or bar, YoY in tooltip)  |                                             |
+--------------------------------------+---------------------------------------------+
```
Measures: `[Revenue YTD]`, `[Revenue YTD YoY %]`, `[Gross Profit]`, `[Gross Margin YoY (pp)]`,
`[Operating Profit]`, `[Forecast Full Year Revenue]`, `[Revenue Actual or Forecast]`,
`[Revenue 3M Moving Avg]`, `[Forecast Lower 95%]`, `[Forecast Upper 95%]`.

### Page 2 - P&L

```
+-------------------------------------------------------------------------------+
| Matrix: rows = P&L lines (Gross Revenue, Returns, Revenue, COGS, Gross Profit, |
| Opex (Assumed), Operating Profit, margins); columns = Year > Quarter > Month    |
| (implemented with a field-parameter or a P&L line calculation group)            |
+--------------------------------------+----------------------------------------+
| Waterfall: Gross Revenue -> Returns  | Opex what-if: Fixed Monthly slider,     |
| -> COGS -> Opex -> Operating Profit  | Variable % slider, Operating Margin card|
+--------------------------------------+----------------------------------------+
```

### Page 3 - Product Performance

```
+-------------------------------------------------------------------------------+
| Category cards: revenue mix % and margin per category                         |
+--------------------------------------+----------------------------------------+
| Top N products by Gross Profit       | Pareto: revenue by product (bars) +     |
| (bar, Top N filter on Product GP Rank)| Cumulative Revenue Share (line, 80% ref)|
+--------------------------------------+----------------------------------------+
| Scatter: margin % (y) vs revenue (x), size = units, colour = category;         |
| quadrants: Stars / Volume drivers / Niche / Review                             |
+-------------------------------------------------------------------------------+
```

### Page 4 - Regional Performance

```
+-------------------------------------------------------------------------------+
| Map (bubble = revenue, colour = YTD YoY %)                                     |
+--------------------------------------+----------------------------------------+
| Region table: revenue, share, GP,    | Region vs Company Margin (pp) diverging |
| margin, YTD CY, YTD PY, YoY %        | bar                                     |
+--------------------------------------+----------------------------------------+
```

### Page 5 - Forecast detail
Line with actuals, three baseline methods (MA3 flat, linear trend, trend x seasonal) and the band;
table of `forecast_backtest.csv` results (MAE, MAPE, bias per method) so users can see how the methods
compare on a hold-out window before trusting any of them. The linear trend is the default reference
because it is the simplest to explain; switch the reference if the full-data back-test favours another method.

Tooltips: report-page tooltip with Revenue, GP, margin and YoY for any product or region hover.
Bookmarks: "Show forecast methods" toggle on Page 5.

## Tableau workbook

| Dashboard | Sheets | Interactions |
|---|---|---|
| Executive Overview | BANs (Revenue CYTD, YoY, GP, Margin, Op Profit), actual+forecast dual-axis line, category bars, region map | Filter action map -> all; `p.Metric` swaps trend and map metric |
| P&L | Text-table P&L by quarter, waterfall (Gantt-bar technique) | Opex parameters on the dashboard |
| Products | Top N bar (`p.Top N`), Pareto (RUNNING_SUM / TOTAL), margin vs revenue scatter | Highlight action on category |
| Regions | Map, region table with YTD CY/PY, margin vs company diverging bar | Hierarchy drill continent > country > region |

## Accessibility and governance

- Alt text on every visual describing the message, not the chart type.
- Tab order set top-left to bottom-right; keyboard focus visible.
- Every KPI card has an info tooltip with the definition from [BusinessRequirements.md](BusinessRequirements.md).
- "Data through" date is computed from the last sale date, not refresh time.
