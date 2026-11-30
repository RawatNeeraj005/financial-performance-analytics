-- =============================================================================
-- 06_data_quality_checks.sql  -  one row per check; run_all.py fails on 'error' rows > 0
-- =============================================================================
DROP VIEW IF EXISTS vw_dq_results;
CREATE VIEW vw_dq_results AS
SELECT 'sales_rows_reconcile_raw_to_fact' AS check_name,
       ABS((SELECT COUNT(*) FROM raw_sales) - (SELECT COUNT(*) FROM fact_sales)) AS failed_rows,
       'error' AS severity
UNION ALL
SELECT 'returns_rows_reconcile_raw_to_fact',
       ABS((SELECT COUNT(*) FROM raw_returns) - (SELECT COUNT(*) FROM fact_returns)), 'error'
UNION ALL
SELECT 'sales_order_line_unique',
       (SELECT COUNT(*) FROM (SELECT order_number, order_line_item FROM fact_sales
                              GROUP BY order_number, order_line_item HAVING COUNT(*) > 1) d), 'error'
UNION ALL
SELECT 'sales_dates_parsed',
       (SELECT COUNT(*) FROM stg_sales WHERE date(order_date) IS NULL OR date(stock_date) IS NULL), 'error'
UNION ALL
SELECT 'sales_dates_in_calendar',
       (SELECT COUNT(*) FROM fact_sales f LEFT JOIN dim_date d ON d.date_key = f.order_date_key
         WHERE d.date_key IS NULL), 'error'
UNION ALL
SELECT 'sales_unknown_product',   (SELECT COUNT(*) FROM fact_sales   WHERE product_key   = -1), 'error'
UNION ALL
SELECT 'sales_unknown_territory', (SELECT COUNT(*) FROM fact_sales   WHERE territory_key = -1), 'error'
UNION ALL
SELECT 'sales_unknown_customer',  (SELECT COUNT(*) FROM fact_sales   WHERE customer_key  = -1), 'warning'
UNION ALL
SELECT 'returns_unknown_product', (SELECT COUNT(*) FROM fact_returns WHERE product_key   = -1), 'error'
UNION ALL
SELECT 'quantity_positive',       (SELECT COUNT(*) FROM fact_sales WHERE order_quantity <= 0), 'error'
UNION ALL
SELECT 'price_not_below_cost',    (SELECT COUNT(*) FROM dim_product WHERE product_key <> -1 AND unit_price < unit_cost), 'warning'
UNION ALL
SELECT 'stock_date_before_order_date', (SELECT COUNT(*) FROM fact_sales WHERE stock_age_days < 0), 'warning'
UNION ALL
-- Returns of a product/territory pair never sold indicate a data issue (or sales outside the extract)
SELECT 'returns_without_matching_sales',
       (SELECT COUNT(*) FROM fact_returns r
         WHERE NOT EXISTS (SELECT 1 FROM fact_sales s
                           WHERE s.product_key = r.product_key AND s.territory_key = r.territory_key)), 'warning'
UNION ALL
-- P&L must tie: sum of monthly net revenue = facts
SELECT 'pnl_ties_to_facts',
       CASE WHEN ABS((SELECT SUM(net_revenue) FROM vw_pnl_monthly)
                     - ((SELECT SUM(gross_revenue) FROM fact_sales)
                        - (SELECT SUM(return_value) FROM fact_returns
                            WHERE return_date_key BETWEEN (SELECT MIN(order_date_key) FROM fact_sales)
                                                      AND (SELECT MAX(order_date_key) FROM fact_sales)))) > 0.05
            THEN 1 ELSE 0 END, 'error';
