-- =============================================================================
-- 01_staging.sql  -  Bronze -> Silver
-- Input : raw_* tables (CSV loaded as TEXT by sql/run_all.py; raw_sales = UNION of the yearly files)
-- Output: stg_* tables, typed and cleaned.
-- Dialect: portable SQL validated on SQLite 3. T-SQL equivalents noted inline.
-- =============================================================================

-- Date parsing: source dates are M/D/YYYY text. ISO input (YYYY-MM-DD) is also accepted so the
-- pipeline survives a source format change.
-- T-SQL / Fabric Warehouse: TRY_CONVERT(date, <col>, 101)

DROP TABLE IF EXISTS stg_sales;
CREATE TABLE stg_sales AS
WITH parsed AS (
    SELECT
        r.*,
        TRIM(OrderDate) AS od,
        TRIM(StockDate) AS sd
    FROM raw_sales r
)
SELECT
    CASE WHEN od LIKE '____-__-__' THEN od ELSE
        printf('%04d-%02d-%02d',
               CAST(substr(od, -4) AS INTEGER),
               CAST(substr(od, 1, instr(od, '/') - 1) AS INTEGER),
               CAST(substr(od, instr(od, '/') + 1,
                           instr(substr(od, instr(od, '/') + 1), '/') - 1) AS INTEGER)) END AS order_date,
    CASE WHEN sd LIKE '____-__-__' THEN sd ELSE
        printf('%04d-%02d-%02d',
               CAST(substr(sd, -4) AS INTEGER),
               CAST(substr(sd, 1, instr(sd, '/') - 1) AS INTEGER),
               CAST(substr(sd, instr(sd, '/') + 1,
                           instr(substr(sd, instr(sd, '/') + 1), '/') - 1) AS INTEGER)) END AS stock_date,
    TRIM(OrderNumber)                    AS order_number,
    CAST(OrderLineItem AS INTEGER)       AS order_line_item,
    CAST(ProductKey    AS INTEGER)       AS product_key,
    CAST(CustomerKey   AS INTEGER)       AS customer_key,
    CAST(TerritoryKey  AS INTEGER)       AS territory_key,
    CAST(OrderQuantity AS INTEGER)       AS order_quantity,
    source_file
FROM parsed;

DROP TABLE IF EXISTS stg_returns;
CREATE TABLE stg_returns AS
WITH parsed AS (SELECT r.*, TRIM(ReturnDate) AS rd FROM raw_returns r)
SELECT
    CASE WHEN rd LIKE '____-__-__' THEN rd ELSE
        printf('%04d-%02d-%02d',
               CAST(substr(rd, -4) AS INTEGER),
               CAST(substr(rd, 1, instr(rd, '/') - 1) AS INTEGER),
               CAST(substr(rd, instr(rd, '/') + 1,
                           instr(substr(rd, instr(rd, '/') + 1), '/') - 1) AS INTEGER)) END AS return_date,
    CAST(TerritoryKey   AS INTEGER) AS territory_key,
    CAST(ProductKey     AS INTEGER) AS product_key,
    CAST(ReturnQuantity AS INTEGER) AS return_quantity
FROM parsed;

DROP TABLE IF EXISTS stg_product;
CREATE TABLE stg_product AS
SELECT
    CAST(p.ProductKey AS INTEGER)            AS product_key,
    TRIM(p.ProductSKU)                       AS product_sku,
    TRIM(p.ProductName)                      AS product_name,
    TRIM(p.ModelName)                        AS model_name,
    NULLIF(TRIM(p.ProductColor), 'NA')       AS product_color,
    NULLIF(TRIM(p.ProductSize),  'NA')       AS product_size,
    CAST(p.ProductCost  AS REAL)             AS unit_cost,      -- T-SQL: DECIMAL(19,4)
    CAST(p.ProductPrice AS REAL)             AS unit_price,
    TRIM(s.SubcategoryName)                  AS subcategory,
    TRIM(c.CategoryName)                     AS category
FROM raw_products p
LEFT JOIN raw_product_subcategories s ON s.ProductSubcategoryKey = p.ProductSubcategoryKey
LEFT JOIN raw_product_categories    c ON c.ProductCategoryKey    = s.ProductCategoryKey;

DROP TABLE IF EXISTS stg_territory;
CREATE TABLE stg_territory AS
SELECT CAST(SalesTerritoryKey AS INTEGER) AS territory_key,
       TRIM(Region) AS region, TRIM(Country) AS country, TRIM(Continent) AS continent
FROM raw_territories;

-- Customers: personal fields (prefix, names, e-mail, birth date) are deliberately NOT carried into
-- silver. Analytics only needs demographics; age is derived as a band.
DROP TABLE IF EXISTS stg_customer;
CREATE TABLE stg_customer AS
WITH parsed AS (SELECT c.*, TRIM(BirthDate) AS bd FROM raw_customers c)
SELECT
    CAST(CustomerKey AS INTEGER) AS customer_key,
    TRIM(Gender)                 AS gender,
    TRIM(MaritalStatus)          AS marital_status,
    CAST(REPLACE(REPLACE(TRIM(AnnualIncome), '$', ''), ',', '') AS INTEGER) AS annual_income,
    CAST(TotalChildren AS INTEGER) AS total_children,
    TRIM(EducationLevel)         AS education_level,
    TRIM(Occupation)             AS occupation,
    CASE WHEN TRIM(HomeOwner) = 'Y' THEN 1 ELSE 0 END AS is_home_owner,
    CAST(substr(bd, -4) AS INTEGER) AS birth_year
FROM parsed;
