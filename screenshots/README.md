# Screenshots

Power BI and Tableau cannot be rendered in this repository, so no screenshots are committed yet.
After building the dashboards (see [../DashboardDesign.md](../DashboardDesign.md)), capture the files below
at 1280 x 720 or 1920 x 1080, PNG, and state in each caption whether the synthetic sample or the full
Kaggle dataset was loaded.

| File name | What to capture |
|---|---|
| `pbi_01_executive_summary.png` | Page 1, Year = 2017, no other filters, forecast visible |
| `pbi_02_pnl_matrix_waterfall.png` | Page 2 with opex sliders at defaults |
| `pbi_02b_opex_scenario.png` | Page 2 with Variable % moved to 20% (shows assumption sensitivity) |
| `pbi_03_product_pareto.png` | Page 3 Pareto + Top 10 |
| `pbi_04_regional.png` | Page 4 map + region table |
| `pbi_05_forecast_methods.png` | Page 5 with all methods and the back-test table |
| `pbi_model_view.png` | Model view: two facts, conformed dimensions |
| `tableau_executive_overview.png` | Executive Overview dashboard |
| `tableau_products.png` | Products dashboard with Pareto |
| `tableau_regions.png` | Regions dashboard drilled to country |

## Wireframe - Executive Summary

```
+--------------------------------------------------------------------------+
| Year | Continent | Category                     Data through 30 Jun 2017 |
+---------+----------+-----------+------------------+-----------------------+
| Revenue | Gross    | Gross     | Operating Profit | Forecast Full Year    |
| YTD     | Profit   | Margin %  | (assumed opex)   |                       |
+---------+----------+-----------+------------------+-----------------------+
|  Revenue  ___/\__/\___/\_ _ _ _ (forecast, dashed, shaded band)           |
+-------------------------------------+------------------------------------+
| Revenue by region (map / bars)      | Revenue + margin by category        |
+-------------------------------------+------------------------------------+
```

## Wireframe - P&L waterfall

```
Gross Revenue |##########################|
Returns                                |-##|
COGS                     |-##############|
Opex (assumed)    |-#####|
Operating Profit  |######|
```
