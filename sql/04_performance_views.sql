-- =============================================================================
-- 04_performance_views.sql  -  Product and regional performance
-- Returns are allocated by product and territory (the grains both facts share).
-- =============================================================================

-- ---------- Product performance with ranking and ABC (Pareto) class ---------------
DROP VIEW IF EXISTS vw_product_performance;
CREATE VIEW vw_product_performance AS
WITH s AS (
    SELECT product_key, SUM(order_quantity) AS units_sold, SUM(gross_revenue) AS gross_revenue,
           SUM(cogs) AS cogs
    FROM fact_sales GROUP BY product_key
),
r AS (
    SELECT product_key, SUM(return_quantity) AS units_returned, SUM(return_value) AS returns_value
    FROM fact_returns GROUP BY product_key
),
p AS (
    SELECT dp.category, dp.subcategory, dp.product_name, dp.list_margin_pct,
           s.units_sold, COALESCE(r.units_returned, 0) AS units_returned,
           s.gross_revenue - COALESCE(r.returns_value, 0)                 AS net_revenue,
           s.gross_revenue - COALESCE(r.returns_value, 0) - s.cogs        AS gross_profit
    FROM s
    JOIN dim_product dp ON dp.product_key = s.product_key
    LEFT JOIN r ON r.product_key = s.product_key
),
ranked AS (
    SELECT p.*,
           SUM(net_revenue) OVER (ORDER BY net_revenue DESC
                                  ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
             / SUM(net_revenue) OVER ()                                    AS cum_revenue_share
    FROM p
)
SELECT
    category, subcategory, product_name, units_sold, units_returned,
    ROUND(net_revenue, 2)                                         AS net_revenue,
    ROUND(gross_profit, 2)                                        AS gross_profit,
    ROUND(gross_profit / NULLIF(net_revenue, 0), 4)               AS gross_margin_pct,
    ROUND(1.0 * units_returned / NULLIF(units_sold, 0), 4)        AS return_rate_units,
    RANK() OVER (PARTITION BY category ORDER BY gross_profit DESC) AS gp_rank_in_category,
    ROUND(cum_revenue_share, 4)                                   AS cum_revenue_share,
    CASE WHEN cum_revenue_share - net_revenue / SUM(net_revenue) OVER () < 0.80 THEN 'A'
         WHEN cum_revenue_share - net_revenue / SUM(net_revenue) OVER () < 0.95 THEN 'B'
         ELSE 'C' END                                             AS abc_class   -- A = products that make the first 80%
FROM ranked;

-- ---------- Category performance (mix) ---------------------------------------------
DROP VIEW IF EXISTS vw_category_performance;
CREATE VIEW vw_category_performance AS
SELECT
    category,
    SUM(units_sold)                                               AS units_sold,
    ROUND(SUM(net_revenue), 2)                                    AS net_revenue,
    ROUND(SUM(gross_profit), 2)                                   AS gross_profit,
    ROUND(SUM(gross_profit) / NULLIF(SUM(net_revenue), 0), 4)     AS gross_margin_pct,
    ROUND(SUM(net_revenue) / SUM(SUM(net_revenue)) OVER (), 4)    AS revenue_mix_pct,
    ROUND(SUM(gross_profit) / SUM(SUM(gross_profit)) OVER (), 4)  AS profit_mix_pct
FROM vw_product_performance
GROUP BY category;

-- ---------- Regional performance with YoY on the like-for-like window ----------------
DROP VIEW IF EXISTS vw_regional_performance;
CREATE VIEW vw_regional_performance AS
WITH last_day AS (
    SELECT month AS m, CAST(strftime('%d', full_date) AS INTEGER) AS dd, year AS y
    FROM dim_date WHERE date_key = (SELECT MAX(order_date_key) FROM fact_sales)
),
s AS (
    SELECT f.territory_key,
           SUM(f.gross_revenue) AS gross_revenue,
           SUM(f.cogs)          AS cogs,
           SUM(CASE WHEN d.year = l.y     AND (d.month < l.m OR (d.month = l.m AND CAST(strftime('%d', d.full_date) AS INTEGER) <= l.dd))
                    THEN f.gross_revenue ELSE 0 END) AS ytd_cy,
           SUM(CASE WHEN d.year = l.y - 1 AND (d.month < l.m OR (d.month = l.m AND CAST(strftime('%d', d.full_date) AS INTEGER) <= l.dd))
                    THEN f.gross_revenue ELSE 0 END) AS ytd_py
    FROM fact_sales f
    JOIN dim_date d ON d.date_key = f.order_date_key
    CROSS JOIN last_day l
    GROUP BY f.territory_key
),
r AS (SELECT territory_key, SUM(return_value) AS returns_value FROM fact_returns GROUP BY territory_key)
SELECT
    t.continent, t.country, t.region,
    ROUND(s.gross_revenue - COALESCE(r.returns_value, 0), 2)                         AS net_revenue,
    ROUND(s.gross_revenue - COALESCE(r.returns_value, 0) - s.cogs, 2)                AS gross_profit,
    ROUND((s.gross_revenue - COALESCE(r.returns_value, 0) - s.cogs)
          / NULLIF(s.gross_revenue - COALESCE(r.returns_value, 0), 0), 4)            AS gross_margin_pct,
    ROUND((s.gross_revenue - COALESCE(r.returns_value, 0))
          / SUM(s.gross_revenue - COALESCE(r.returns_value, 0)) OVER (), 4)          AS revenue_share,
    ROUND(s.ytd_cy, 2)                                                               AS ytd_gross_revenue_cy,
    ROUND(s.ytd_py, 2)                                                               AS ytd_gross_revenue_py,
    ROUND(s.ytd_cy / NULLIF(s.ytd_py, 0) - 1, 4)                                     AS ytd_yoy_pct
FROM s
JOIN dim_territory t ON t.territory_key = s.territory_key
LEFT JOIN r ON r.territory_key = s.territory_key;
