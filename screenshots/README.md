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

## Dashboard mockups (rendered design mockups, not screenshots)

These PNGs are design mockups, not Power BI and Tableau screenshots. They follow the page layouts in the dashboard design doc and every number on them is computed from the synthetic sample by `screenshots/mockups/generate_mockups.py`, which runs the SQL layer in `sql/01..06` (run in an in-memory SQLite database) and the back-test logic in `python/forecast_baseline.py`. The canvas is deliberately neutral (no product UI, logos or fonts) and each image carries a "Design mockup - synthetic sample data" footer. Charts follow a shared standard: one value axis per chart, so dual-axis visuals in the design doc are drawn as stacked single-axis panels, and pie tiles as segmented bars. The real screenshots listed above are still to be captured; the mockups do not replace them.

```bash
pip install -r python/requirements.txt matplotlib
python screenshots/mockups/generate_mockups.py   # writes screenshots/mockups/*.png (3200 x 1800, 16:9)
```

**Power BI page 1 - Executive Summary**

![Power BI page 1 - Executive Summary - design mockup](mockups/pbi_mock_01_executive_summary.png)

*Design mockup rendered from synthetic sample data; real screenshots to be added after building in Power BI and Tableau.*

**Power BI page 2 - P&L matrix, waterfall and opex what-if**

![Power BI page 2 - P&L matrix, waterfall and opex what-if - design mockup](mockups/pbi_mock_02_pnl_waterfall.png)

*Design mockup rendered from synthetic sample data; real screenshots to be added after building in Power BI and Tableau.*

**Power BI page 3 - Product Performance**

![Power BI page 3 - Product Performance - design mockup](mockups/pbi_mock_03_product_pareto.png)

*Design mockup rendered from synthetic sample data; real screenshots to be added after building in Power BI and Tableau.*

**Power BI page 4 - Regional Performance**

![Power BI page 4 - Regional Performance - design mockup](mockups/pbi_mock_04_regional.png)

*Design mockup rendered from synthetic sample data; real screenshots to be added after building in Power BI and Tableau.*

**Power BI page 5 - Forecast detail**

![Power BI page 5 - Forecast detail - design mockup](mockups/pbi_mock_05_forecast_methods.png)

*Design mockup rendered from synthetic sample data; real screenshots to be added after building in Power BI and Tableau.*

**Tableau - Executive Overview dashboard**

![Tableau - Executive Overview dashboard - design mockup](mockups/tableau_mock_executive_overview.png)

*Design mockup rendered from synthetic sample data; real screenshots to be added after building in Power BI and Tableau.*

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
