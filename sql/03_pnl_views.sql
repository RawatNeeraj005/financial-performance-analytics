-- =============================================================================
-- 03_pnl_views.sql  -  P&L-style reporting views
--
-- P&L lines (all derived; the dataset has no general ledger):
--   Gross Revenue      = SUM(qty x list price)                         fact_sales
--   Returns            = SUM(returned qty x list price)                fact_returns
--   Net Revenue        = Gross Revenue - Returns
--   COGS               = SUM(qty x unit cost) [- returned cost if restocked]
--   Gross Profit       = Net Revenue - COGS
--   Operating Expenses = ASSUMPTION (dataset has no opex):
--                        fixed monthly amount + variable % of Net Revenue  (cfg_assumptions)
--   Operating Profit   = Gross Profit - Operating Expenses
-- =============================================================================

DROP TABLE IF EXISTS cfg_assumptions;
CREATE TABLE cfg_assumptions (
    name  TEXT PRIMARY KEY,
    value REAL NOT NULL,
    note  TEXT NOT NULL
);
INSERT INTO cfg_assumptions VALUES
  ('opex_fixed_monthly',      2500.00, 'ASSUMPTION - illustrative fixed opex per month sized for the SAMPLE (rent, salaries). Rescale for the full dataset or replace with GL actuals.'),
  ('opex_variable_pct',          0.10, 'ASSUMPTION - selling/fulfilment opex as % of Net Revenue.'),
  ('returned_goods_restocked',   0.00, 'ASSUMPTION - 0 = returned goods written off (COGS not reversed, conservative); 1 = restocked.');

-- ---------- Monthly P&L ---------------------------------------------------------
DROP VIEW IF EXISTS vw_pnl_monthly;
CREATE VIEW vw_pnl_monthly AS
WITH months AS (                                     -- every month from first to last SALE month
    SELECT DISTINCT d.year, d.month, d.year_month, d.month_start
    FROM dim_date d
    WHERE d.date_key BETWEEN (SELECT MIN(order_date_key) FROM fact_sales)
                         AND (SELECT MAX(order_date_key) FROM fact_sales)
),
sales AS (
    SELECT d.year_month, SUM(f.gross_revenue) AS gross_revenue, SUM(f.cogs) AS cogs,
           SUM(f.order_quantity) AS units, COUNT(DISTINCT f.order_number) AS orders
    FROM fact_sales f JOIN dim_date d ON d.date_key = f.order_date_key
    GROUP BY d.year_month
),
rets AS (
    SELECT d.year_month, SUM(r.return_value) AS returns_value, SUM(r.return_cost) AS return_cost,
           SUM(r.return_quantity) AS units_returned
    FROM fact_returns r JOIN dim_date d ON d.date_key = r.return_date_key
    GROUP BY d.year_month
),
a AS (
    SELECT MAX(CASE WHEN name = 'opex_fixed_monthly'       THEN value END) AS fixed_opex,
           MAX(CASE WHEN name = 'opex_variable_pct'        THEN value END) AS var_pct,
           MAX(CASE WHEN name = 'returned_goods_restocked' THEN value END) AS restocked
    FROM cfg_assumptions
),
base AS (
    SELECT m.year, m.month, m.year_month, m.month_start,
           COALESCE(s.orders, 0)                               AS orders,
           COALESCE(s.units, 0)                                AS units_sold,
           COALESCE(r.units_returned, 0)                       AS units_returned,
           COALESCE(s.gross_revenue, 0)                        AS gross_revenue,
           COALESCE(r.returns_value, 0)                        AS returns_value,
           COALESCE(s.gross_revenue, 0) - COALESCE(r.returns_value, 0) AS net_revenue,
           COALESCE(s.cogs, 0) - a.restocked * COALESCE(r.return_cost, 0) AS cogs,
           a.fixed_opex, a.var_pct
    FROM months m
    LEFT JOIN sales s ON s.year_month = m.year_month
    LEFT JOIN rets  r ON r.year_month = m.year_month
    CROSS JOIN a
)
SELECT
    year, month, year_month, month_start, orders, units_sold, units_returned,
    ROUND(gross_revenue, 2)                                         AS gross_revenue,
    ROUND(returns_value, 2)                                         AS returns_value,
    ROUND(net_revenue, 2)                                           AS net_revenue,
    ROUND(cogs, 2)                                                  AS cogs,
    ROUND(net_revenue - cogs, 2)                                    AS gross_profit,
    ROUND((net_revenue - cogs) / NULLIF(net_revenue, 0), 4)         AS gross_margin_pct,
    ROUND(fixed_opex + var_pct * net_revenue, 2)                    AS opex_assumed,
    ROUND(net_revenue - cogs - (fixed_opex + var_pct * net_revenue), 2) AS operating_profit,
    ROUND((net_revenue - cogs - (fixed_opex + var_pct * net_revenue)) / NULLIF(net_revenue, 0), 4) AS operating_margin_pct
FROM base;

-- ---------- Annual P&L with YoY (full calendar years; 2017 is partial - see LFL view) ----
DROP VIEW IF EXISTS vw_pnl_annual;
CREATE VIEW vw_pnl_annual AS
WITH y AS (
    SELECT year, COUNT(*) AS months_of_data,
           SUM(gross_revenue) AS gross_revenue, SUM(returns_value) AS returns_value,
           SUM(net_revenue) AS net_revenue, SUM(cogs) AS cogs, SUM(gross_profit) AS gross_profit,
           SUM(opex_assumed) AS opex_assumed, SUM(operating_profit) AS operating_profit
    FROM vw_pnl_monthly GROUP BY year
)
SELECT
    year, months_of_data,
    ROUND(net_revenue, 2)                                              AS net_revenue,
    ROUND(gross_profit, 2)                                             AS gross_profit,
    ROUND(gross_profit / NULLIF(net_revenue, 0), 4)                    AS gross_margin_pct,
    ROUND(operating_profit, 2)                                         AS operating_profit,
    ROUND(operating_profit / NULLIF(net_revenue, 0), 4)                AS operating_margin_pct,
    ROUND(returns_value / NULLIF(gross_revenue, 0), 4)                 AS returns_rate_value,
    -- YoY only when both years are complete; otherwise NULL to stop misleading partial-year comparisons
    CASE WHEN months_of_data = 12 AND LAG(months_of_data) OVER (ORDER BY year) = 12
         THEN ROUND(net_revenue / LAG(net_revenue) OVER (ORDER BY year) - 1, 4) END AS net_revenue_yoy_pct
FROM y;

-- ---------- Like-for-like YTD: same calendar window each year up to the last sale date ----
DROP VIEW IF EXISTS vw_ytd_like_for_like;
CREATE VIEW vw_ytd_like_for_like AS
WITH last_day AS (
    SELECT d.month AS m, CAST(strftime('%d', d.full_date) AS INTEGER) AS dd
    FROM dim_date d WHERE d.date_key = (SELECT MAX(order_date_key) FROM fact_sales)
),
ytd AS (
    SELECT d.year,
           SUM(f.gross_revenue) AS gross_revenue,
           SUM(f.gross_profit)  AS gross_profit_before_returns,
           COUNT(DISTINCT f.order_number) AS orders
    FROM fact_sales f
    JOIN dim_date d ON d.date_key = f.order_date_key
    CROSS JOIN last_day l
    WHERE d.month < l.m OR (d.month = l.m AND CAST(strftime('%d', d.full_date) AS INTEGER) <= l.dd)
    GROUP BY d.year
)
SELECT
    year,
    (SELECT printf('Jan 1 - %s %d', CASE m WHEN 1 THEN 'Jan' WHEN 2 THEN 'Feb' WHEN 3 THEN 'Mar'
        WHEN 4 THEN 'Apr' WHEN 5 THEN 'May' WHEN 6 THEN 'Jun' WHEN 7 THEN 'Jul' WHEN 8 THEN 'Aug'
        WHEN 9 THEN 'Sep' WHEN 10 THEN 'Oct' WHEN 11 THEN 'Nov' ELSE 'Dec' END, dd) FROM last_day) AS window,
    orders,
    ROUND(gross_revenue, 2)                                              AS ytd_gross_revenue,
    ROUND(gross_revenue / LAG(gross_revenue) OVER (ORDER BY year) - 1, 4) AS ytd_revenue_yoy_pct,
    ROUND(gross_profit_before_returns, 2)                                AS ytd_gross_profit_before_returns,
    ROUND(gross_profit_before_returns / NULLIF(gross_revenue, 0), 4)     AS ytd_gross_margin_pct
FROM ytd;
