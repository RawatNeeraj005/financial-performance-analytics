-- =============================================================================
-- 05_forecast_baseline.sql  -  Transparent revenue forecast baseline in SQL
--
-- Methods (deliberately simple and explainable; a baseline to beat, not a final model):
--   1. 3-month trailing moving average  (flat forecast = last MA3)
--   2. Ordinary least squares linear trend on month index t = 1..n
--        slope     = (n*Sum(t*y) - Sum(t)*Sum(y)) / (n*Sum(t^2) - Sum(t)^2)
--        intercept = (Sum(y) - slope*Sum(t)) / n
--   3. Linear trend x seasonal index (avg of actual / fitted by calendar month)
-- Approximate 95% band on method 2 = +/- 1.96 x residual standard deviation
-- (ignores parameter uncertainty - good enough for an executive baseline, stated as such).
--
-- python/forecast_baseline.py recomputes method 2 with numpy and back-tests all methods.
-- Uses SQLite math functions (sqrt). T-SQL: SQRT() is native; recursive CTE syntax is the same
-- minus the RECURSIVE keyword.
-- =============================================================================

DROP TABLE IF EXISTS cfg_forecast;
CREATE TABLE cfg_forecast (name TEXT PRIMARY KEY, value INTEGER NOT NULL);
INSERT INTO cfg_forecast VALUES ('horizon_months', 6);

-- ---------- Actuals series with moving average and fitted trend -----------------------
DROP VIEW IF EXISTS vw_forecast_series;
CREATE VIEW vw_forecast_series AS
WITH series AS (
    SELECT ROW_NUMBER() OVER (ORDER BY month_start) AS t, month_start, month, net_revenue AS y
    FROM vw_pnl_monthly
),
fit AS (
    SELECT COUNT(*) AS n, SUM(t) AS st, SUM(y) AS sy, SUM(t * y) AS sty, SUM(t * t) AS stt FROM series
),
coef AS (
    SELECT (n * sty - st * sy) / (n * stt - st * st)                         AS slope,
           (sy - ((n * sty - st * sy) / (n * stt - st * st)) * st) / n        AS intercept
    FROM fit
)
SELECT
    s.t, s.month_start, s.month, ROUND(s.y, 2) AS actual_net_revenue,
    ROUND(AVG(s.y) OVER (ORDER BY s.t ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS ma3,
    ROUND(c.intercept + c.slope * s.t, 2)                                           AS trend_fitted,
    ROUND(c.slope, 4)     AS slope_per_month,
    ROUND(c.intercept, 4) AS intercept
FROM series s CROSS JOIN coef c;

-- ---------- Forecast for the next N months ----------------------------------------
DROP VIEW IF EXISTS vw_revenue_forecast;
CREATE VIEW vw_revenue_forecast AS
WITH RECURSIVE
last AS (
    SELECT MAX(t) AS n, MAX(month_start) AS last_month,
           MAX(slope_per_month) AS slope, MAX(intercept) AS intercept
    FROM vw_forecast_series
),
last_ma3 AS (SELECT ma3 FROM vw_forecast_series WHERE t = (SELECT n FROM last)),
resid AS (   -- residual std dev of the trend fit (n - 2 degrees of freedom)
    SELECT sqrt(SUM((actual_net_revenue - trend_fitted) * (actual_net_revenue - trend_fitted))
                / (COUNT(*) - 2)) AS sd
    FROM vw_forecast_series
),
seasonal AS (   -- average actual/fitted ratio per calendar month, normalised to mean 1
    SELECT month, AVG(actual_net_revenue / NULLIF(trend_fitted, 0)) AS raw_idx
    FROM vw_forecast_series GROUP BY month
),
seasonal_norm AS (
    SELECT month, raw_idx / (SELECT AVG(raw_idx) FROM seasonal) AS idx FROM seasonal
),
horizon(h) AS (
    SELECT 1
    UNION ALL
    SELECT h + 1 FROM horizon WHERE h < (SELECT value FROM cfg_forecast WHERE name = 'horizon_months')
)
SELECT
    h                                                               AS months_ahead,
    date(l.last_month, '+' || h || ' months')                       AS month_start,
    ROUND((SELECT ma3 FROM last_ma3), 2)                            AS forecast_ma3_flat,
    ROUND(l.intercept + l.slope * (l.n + h), 2)                     AS forecast_linear_trend,
    ROUND((l.intercept + l.slope * (l.n + h)) * COALESCE(sn.idx, 1), 2) AS forecast_trend_seasonal,
    ROUND(l.intercept + l.slope * (l.n + h) - 1.96 * r.sd, 2)       AS trend_lower_95_approx,
    ROUND(l.intercept + l.slope * (l.n + h) + 1.96 * r.sd, 2)       AS trend_upper_95_approx
FROM horizon
CROSS JOIN last l
CROSS JOIN resid r
LEFT JOIN seasonal_norm sn
       ON sn.month = CAST(strftime('%m', date(l.last_month, '+' || h || ' months')) AS INTEGER);
