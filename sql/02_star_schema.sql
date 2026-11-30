-- =============================================================================
-- 02_star_schema.sql  -  Silver -> Gold star schema
--
--   dim_date ─┐                   ┌─ dim_date
--   dim_product ─┼──< fact_sales     fact_returns >──┼─ dim_product
--   dim_territory┤                   └─ dim_territory
--   dim_customer ┘
--
-- Two facts at different grains share conformed dimensions (date, product, territory).
-- Returns are NOT linked to orders in the source, so they cannot be a column on fact_sales.
--
-- Pricing assumption: the source has only the CURRENT list price/cost per product, so
-- revenue = quantity x ProductPrice and COGS = quantity x ProductCost (no discounts, no
-- historical price changes). Documented in BusinessRequirements.md.
-- =============================================================================

-- ---------- dim_date (conformed, from the Calendar file) -------------------------
DROP TABLE IF EXISTS dim_date;
CREATE TABLE dim_date AS
WITH d AS (
    SELECT DISTINCT
        printf('%04d-%02d-%02d',
               CAST(substr(TRIM(Date), -4) AS INTEGER),
               CAST(substr(TRIM(Date), 1, instr(TRIM(Date), '/') - 1) AS INTEGER),
               CAST(substr(TRIM(Date), instr(TRIM(Date), '/') + 1,
                           instr(substr(TRIM(Date), instr(TRIM(Date), '/') + 1), '/') - 1) AS INTEGER)) AS dt
    FROM raw_calendar
)
SELECT
    CAST(strftime('%Y%m%d', dt) AS INTEGER)              AS date_key,
    dt                                                   AS full_date,
    CAST(strftime('%Y', dt) AS INTEGER)                  AS year,
    (CAST(strftime('%m', dt) AS INTEGER) + 2) / 3        AS quarter,
    CAST(strftime('%m', dt) AS INTEGER)                  AS month,
    CASE CAST(strftime('%m', dt) AS INTEGER)
        WHEN 1 THEN 'Jan' WHEN 2 THEN 'Feb' WHEN 3 THEN 'Mar' WHEN 4 THEN 'Apr'
        WHEN 5 THEN 'May' WHEN 6 THEN 'Jun' WHEN 7 THEN 'Jul' WHEN 8 THEN 'Aug'
        WHEN 9 THEN 'Sep' WHEN 10 THEN 'Oct' WHEN 11 THEN 'Nov' ELSE 'Dec' END AS month_name,
    strftime('%Y-%m', dt)                                AS year_month,
    CAST(strftime('%Y', dt) AS INTEGER) * 12 + CAST(strftime('%m', dt) AS INTEGER) AS month_seq,  -- contiguous month number for trend maths
    date(dt, 'start of month')                           AS month_start,
    CAST(strftime('%w', dt) AS INTEGER)                  AS day_of_week,   -- 0 = Sunday
    CASE WHEN strftime('%w', dt) IN ('0', '6') THEN 1 ELSE 0 END AS is_weekend
FROM d;

-- ---------- dim_product (flattened snowflake + unknown member) -------------------
DROP TABLE IF EXISTS dim_product;
CREATE TABLE dim_product AS
SELECT product_key, product_sku, product_name, model_name, product_color, product_size,
       subcategory, category, unit_cost, unit_price,
       ROUND((unit_price - unit_cost) / NULLIF(unit_price, 0), 4) AS list_margin_pct
FROM stg_product
UNION ALL
SELECT -1, 'UNKNOWN', 'Unknown product', 'Unknown', NULL, NULL, 'Unknown', 'Unknown', 0, 0, NULL;

-- ---------- dim_territory ------------------------------------------------------
DROP TABLE IF EXISTS dim_territory;
CREATE TABLE dim_territory AS
SELECT territory_key, region, country, continent FROM stg_territory
UNION ALL
SELECT -1, 'Unknown', 'Unknown', 'Unknown';

-- ---------- dim_customer (no direct identifiers) ---------------------------------
DROP TABLE IF EXISTS dim_customer;
CREATE TABLE dim_customer AS
SELECT
    customer_key, gender, marital_status, education_level, occupation, is_home_owner, total_children,
    CASE WHEN annual_income < 40000 THEN 'Under 40K'
         WHEN annual_income < 80000 THEN '40K-80K'
         WHEN annual_income < 120000 THEN '80K-120K'
         ELSE '120K+' END                                AS income_band,
    CASE WHEN 2017 - birth_year < 35 THEN 'Under 35'
         WHEN 2017 - birth_year < 50 THEN '35-49'
         WHEN 2017 - birth_year < 65 THEN '50-64'
         ELSE '65+' END                                  AS age_band     -- age as of 2017 (end of data)
FROM stg_customer
UNION ALL
SELECT -1, 'Unknown', 'Unknown', 'Unknown', 'Unknown', 0, 0, 'Unknown', 'Unknown';

-- ---------- fact_sales (grain: order line) -------------------------------------
DROP TABLE IF EXISTS fact_sales;
CREATE TABLE fact_sales AS
SELECT
    CAST(strftime('%Y%m%d', s.order_date) AS INTEGER)            AS order_date_key,
    COALESCE(p.product_key, -1)                                  AS product_key,
    COALESCE(c.customer_key, -1)                                 AS customer_key,
    COALESCE(t.territory_key, -1)                                AS territory_key,
    s.order_number,
    s.order_line_item,
    s.order_quantity,
    COALESCE(p.unit_price, 0)                                    AS unit_price,
    COALESCE(p.unit_cost, 0)                                     AS unit_cost,
    ROUND(s.order_quantity * COALESCE(p.unit_price, 0), 2)       AS gross_revenue,
    ROUND(s.order_quantity * COALESCE(p.unit_cost, 0), 2)        AS cogs,
    ROUND(s.order_quantity * (COALESCE(p.unit_price, 0) - COALESCE(p.unit_cost, 0)), 2) AS gross_profit,
    CAST(julianday(s.order_date) - julianday(s.stock_date) AS INTEGER) AS stock_age_days
FROM stg_sales s
LEFT JOIN stg_product   p ON p.product_key   = s.product_key
LEFT JOIN stg_customer  c ON c.customer_key  = s.customer_key
LEFT JOIN stg_territory t ON t.territory_key = s.territory_key;

-- ---------- fact_returns (grain: return date x territory x product) ---------------
DROP TABLE IF EXISTS fact_returns;
CREATE TABLE fact_returns AS
SELECT
    CAST(strftime('%Y%m%d', r.return_date) AS INTEGER)           AS return_date_key,
    COALESCE(p.product_key, -1)                                  AS product_key,
    COALESCE(t.territory_key, -1)                                AS territory_key,
    r.return_quantity,
    ROUND(r.return_quantity * COALESCE(p.unit_price, 0), 2)      AS return_value,   -- refunded at list price
    ROUND(r.return_quantity * COALESCE(p.unit_cost, 0), 2)       AS return_cost
FROM stg_returns r
LEFT JOIN stg_product   p ON p.product_key   = r.product_key
LEFT JOIN stg_territory t ON t.territory_key = r.territory_key;
