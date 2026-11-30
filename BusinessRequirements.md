# Business Requirements

Reference requirements written as they would be for a real engagement. The "company" is the fictional
AdventureWorks bicycle manufacturer and retailer from the public dataset.

## 1. Purpose

Give the executive team one trusted view of financial and operational performance - revenue,
profitability, product and regional contribution, and an outlook for the rest of the year - in both
Power BI and Tableau, from a single governed SQL layer.

## 2. Stakeholders and decisions

| Stakeholder | Decision supported | Primary KPIs |
|---|---|---|
| CEO | Are we growing profitably? Where do we invest? | Revenue, YoY, Operating Profit, Forecast |
| CFO / FP&A | Will we hit the year? How sensitive is profit to opex? | Gross/Operating Margin, Forecast Full Year, opex scenarios |
| Head of Sales | Which regions are growing or slipping? | Regional Revenue, YTD YoY, revenue share |
| Head of Product / Merchandising | Which products to push, fix or drop? | Product GP, margin, return rate, ABC class |
| Operations | Is the return rate under control? | Return rate (value, units) by product/region |

## 3. Functional requirements

| ID | Requirement | Priority | Delivered by |
|---|---|---|---|
| FR-01 | Monthly P&L: gross revenue, returns, net revenue, COGS, gross profit, opex, operating profit, margins | Must | `vw_pnl_monthly`, DAX P&L folder |
| FR-02 | YoY for complete years; like-for-like YTD vs prior YTD for the partial year | Must | `vw_pnl_annual`, `vw_ytd_like_for_like`, DAX time-intelligence folder |
| FR-03 | Margin trend and margin change in percentage points | Must | `Gross Margin YoY (pp)` |
| FR-04 | Revenue forecast for the next 6 months with an uncertainty band | Must | `vw_revenue_forecast`, `python/forecast_baseline.py` |
| FR-05 | Product performance: ranking within category, ABC (Pareto) class, return rate | Must | `vw_product_performance` |
| FR-06 | Regional performance with share of revenue, margin vs company, YTD YoY | Must | `vw_regional_performance` |
| FR-07 | Opex assumption adjustable by the user (what-if) | Should | Power BI what-if parameters, Tableau parameters |
| FR-08 | Drill from KPI to category > product and continent > region | Should | Hierarchies in DataModel.md |
| FR-09 | Same numbers in Power BI and Tableau | Must | Shared SQL layer + mirrored calc definitions |
| FR-10 | Data-quality gate before publishing | Must | `06_data_quality_checks.sql`, `run_all.py` exit code |

## 4. KPI definitions

| KPI | Formula | Notes |
|---|---|---|
| Gross Revenue | SUM(OrderQuantity x ProductPrice) | List price; no discounts in source |
| Returns | SUM(ReturnQuantity x ProductPrice) | Refunded at list price |
| **Revenue** | Gross Revenue - Returns | Headline revenue KPI |
| COGS | SUM(OrderQuantity x ProductCost) | Returned goods written off unless restocking flag = 1 |
| **Gross Profit** | Revenue - COGS | |
| **Margin** | Gross Profit / Revenue | Also Operating Margin = Operating Profit / Revenue |
| Opex (Assumed) | months x fixed monthly opex + variable % x Revenue | **Assumption** - see section 6 |
| **Operating Profit** | Gross Profit - Opex (Assumed) | Illustrative until real opex is supplied |
| **Forecast** | OLS linear trend on monthly Revenue; MA3 and trend x seasonal as comparators | 6-month horizon, approx 95% band = +/- 1.96 x residual SD |
| **Product Performance** | Revenue, GP, margin, GP rank in category, ABC class, return rate | ABC: A = products making the first 80% of revenue |
| **Regional Performance** | Revenue, GP, margin, share, YTD YoY | Returns allocated by territory |

## 5. Non-functional requirements

- Refresh: daily (reference design: Fabric pipeline -> Lakehouse -> Direct Lake semantic model).
- Performance: every executive page renders from one fact scan per visual; no bidirectional filters.
- Security: no customer direct identifiers in the model; RLS by territory if regional managers get access.
- Auditability: every assumption in `cfg_assumptions` with a note; every KPI documented once (this file).
- Accessibility: alt text on all visuals, colour not the only cue, minimum 12pt body text.

## 6. Assumptions and constraints (explicit)

| # | Assumption | Why | Impact if wrong | Owner to confirm |
|---|---|---|---|---|
| A1 | **Opex is not in the dataset.** Modelled as fixed 2,500/month + 10% of Revenue on the sample. | Executive P&L needs an operating line | Operating Profit is illustrative only. On the full dataset the fixed amount must be rescaled (it is sized for the 500-row sample) or replaced with general-ledger actuals | CFO |
| A2 | Revenue and COGS use current list price and cost | Source has no transactional price | Margins ignore discounts and cost changes over time | FP&A |
| A3 | Returned goods are written off (COGS not reversed) | Conservative | Gross profit understated if goods are resold | Operations |
| A4 | Forecast = linear trend baseline; seasonality estimated from 2.5 years | Transparent, explainable | Under-reacts to step changes (e.g. new category launch); band is approximate | FP&A |
| A5 | Data ends 2017-06-30 (partial year) - assumed from the public dataset description | Drives like-for-like YTD logic | If the full file has later data, logic still works (anchored to last sale date) | Data owner |
| A6 | Dataset schema assumed - verify after download | Kaggle page not readable during build | Column renames require updates in `01_staging.sql` | Analytics engineer |

## 7. Out of scope

Budget vs actual (no budget in source), cash flow / balance sheet, customer-level profitability,
currency conversion (all values treated as one currency).

## 8. Acceptance criteria

- `python sql/run_all.py` completes with 0 error-severity DQ failures.
- `python python/forecast_baseline.py` confirms SQL and numpy trend agree (max difference <= 0.05).
- Power BI and Tableau builds reproduce the expected sample KPIs in [DataModel.md](DataModel.md).
- Every KPI on every page has a tooltip or info icon with its definition from section 4.
