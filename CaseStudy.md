# Case Study - Financial & Operational Performance Analytics

*Portfolio reference implementation on the public Kaggle AdventureWorks analytics dataset (fictional
bicycle company). All figures below come from the repo's 500-row synthetic sample and demonstrate the
method only; they are not AdventureWorks or real-company results.*

## Situation

AdventureWorks sells bikes, clothing and accessories across North America, Europe and the Pacific. The
executive team receives sales extracts but has no single view of profitability: revenue is reported
gross of returns, margins are calculated differently in each team's spreadsheet, the current year is
only half complete, and nobody owns a forecast.

## Task

Design and build an executive analytics layer that:
1. Produces a P&L-style view from transactional sales data (revenue to operating profit).
2. Compares the partial year fairly with prior years.
3. Shows which products and regions create the profit.
4. Gives a transparent, testable forecast for the rest of the year.
5. Serves both Power BI and Tableau users with identical numbers.

## Approach

**1. Model the data honestly.** A star schema with two facts (sales lines, returns) sharing date,
product and territory dimensions. Returns have no order number, so they are kept as their own fact
instead of being joined to sales (which would multiply them). Customer identifiers are dropped at
staging.

**2. Make every assumption explicit.** The dataset has no operating expenses, no transactional prices
and no restocking information. Each gap became a named, documented parameter (`cfg_assumptions`,
mirrored as Power BI what-if parameters and Tableau parameters) instead of a hidden constant. Operating
Profit is labelled "assumed opex" wherever it appears.

**3. Compare like with like.** Annual YoY is only computed between complete years. For the partial
year, YTD compares Jan 1 to the last sale date in each year, anchored to the data (not today's date)
via a `DateWithSales` column in Power BI and a `Last Sale Date` FIXED LOD in Tableau.

**4. Forecast with a baseline you can explain, then test it.** SQL computes a 3-month moving
average, an ordinary-least-squares linear trend and a trend x seasonal index, with an approximate 95%
band. A Python script recomputes the trend with numpy to verify the SQL maths and back-tests all methods
on a 6-month hold-out.

**5. One definition, four implementations.** KPI formulas are written once
([BusinessRequirements.md](BusinessRequirements.md)) and implemented in SQL views, DAX, Tableau calculated
fields and Python, with expected sample values listed so any build can be checked.

## Results on the synthetic sample (what was actually run)

| Check | Result |
|---|---|
| SQL build + 14 data-quality checks | Passed (0 error-severity failures) |
| P&L ties back to the fact tables | Yes (DQ check `pnl_ties_to_facts`) |
| SQL vs numpy linear trend | Identical slope (556.9619 per month); max forecast difference 0.006 |
| Back-test, 6-month hold-out (Jan-Jun 2017) | MAPE: trend x seasonal 13.8%, linear trend 14.1%, MA3 27.4%, naive 40.4% |
| Product concentration | 8 of 24 sold products make the first 80% of revenue; bikes 98.3% of revenue |
| Like-for-like YTD | Jan-Jun 2017 gross revenue +33.0% vs Jan-Jun 2016 |

Interpretation limits: the sample was generated with a built-in trend and seasonality, so the
trend-based methods were expected to win. The useful result is that the back-test harness works and the
SQL maths is verified; method choice must be re-made on the full dataset.

## Insights to validate on the full dataset (hypotheses)

1. Revenue is concentrated in bikes; accessories and clothing add margin percentage but little profit.
   *Decision:* bundle accessories with bike sales rather than market them alone.
2. A small set of bike models drives most gross profit (ABC class A). *Decision:* protect availability
   of class A models; review class C range.
3. Regional growth differs sharply from regional size. *Decision:* reallocate sales effort toward
   growing regions with above-company margin.
4. Return rates vary by product. *Decision:* quality review where return rate and revenue are both high.
5. Operating profit is highly sensitive to the opex assumption. *Decision:* obtain GL opex before
   presenting operating margin as fact.

## Business value (expected, to be measured)

- One trusted executive P&L view instead of team-specific spreadsheets.
- A forecast with a stated method, accuracy and band, owned by FP&A and re-tested each month.
- Product and regional decisions grounded in profit, not revenue alone.
- *Target:* forecast MAPE tracked monthly against actuals once live; a threshold agreed with FP&A.

## What I would do next

- Replace the opex assumption with general-ledger data and add budget vs actual.
- Move from list price to transactional price if order-level prices become available.
- Add a proper time-series model (ETS / SARIMA) as a challenger, kept only if it beats the baseline
  in back-tests.
- Deploy on Microsoft Fabric: Lakehouse bronze/silver/gold, Direct Lake semantic model, pipeline-run
  DQ gate that blocks refresh on failure.

## Skills demonstrated

Dimensional modelling (multi-fact, conformed dimensions, unknown members), SQL window functions and
recursive CTEs, least-squares regression in SQL, DAX time intelligence (like-for-like YTD, DATEADD with
data-anchored dates, LINESTX), Tableau LOD and table calculations, Python verification and back-testing,
explicit assumption management, data-quality engineering.
