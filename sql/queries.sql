-- Superstore sales analysis — SQL version (SQLite dialect; window functions need SQLite 3.25+).
-- Table: orders(order_id, order_date, ship_date, customer_id, segment, region, state, category, sub_category,
--               product_name, sales, quantity, discount, profit)   -- built from data/orders.csv
-- Each query is preceded by a "-- name: <id>" marker so sql/run_sql.py can run and check them.
--
-- Definitions: revenue = sales (already net of discount); margin = profit / sales;
-- list-price sales = sales / (1 - discount), so discount % = 1 - SUM(sales) / SUM(list-price sales).

-- name: setup
DROP VIEW IF EXISTS o;
CREATE VIEW o AS
SELECT *,
       sales / (1 - discount)                    AS list_sales,
       CAST(substr(order_date, 1, 4) AS INTEGER) AS yr,
       CAST(substr(order_date, 6, 2) AS INTEGER) AS mth
FROM orders;

-- name: kpis_by_year
SELECT yr,
       ROUND(SUM(sales))                              AS revenue,
       ROUND(SUM(profit))                             AS profit,
       COUNT(DISTINCT order_id)                       AS orders,
       COUNT(DISTINCT customer_id)                    AS customers,
       ROUND(SUM(sales) / COUNT(DISTINCT order_id), 2) AS aov,
       ROUND(100.0 * SUM(profit) / SUM(sales), 1)     AS margin_pct
FROM o
GROUP BY yr
ORDER BY yr;

-- name: monthly_trend
SELECT substr(order_date, 1, 7)  AS month,
       ROUND(SUM(sales))         AS revenue,
       ROUND(SUM(profit))        AS profit,
       COUNT(DISTINCT order_id)  AS orders
FROM o
GROUP BY month
ORDER BY month;

-- name: q4_share
SELECT ROUND(100.0 * SUM(CASE WHEN mth >= 10 THEN sales END) / SUM(sales), 1) AS q4_share_pct FROM o;

-- name: category_margin
SELECT category,
       ROUND(SUM(sales))                                  AS revenue,
       ROUND(SUM(profit))                                 AS profit,
       ROUND(100.0 * SUM(profit) / SUM(sales), 1)         AS margin_pct,
       ROUND(100.0 * (1 - SUM(sales) / SUM(list_sales)), 1) AS avg_discount_pct
FROM o
GROUP BY category
ORDER BY revenue DESC;

-- name: subcategory_margin
SELECT sub_category,
       ROUND(SUM(sales))                          AS revenue,
       ROUND(SUM(profit))                         AS profit,
       ROUND(100.0 * SUM(profit) / SUM(sales), 1) AS margin_pct
FROM o
GROUP BY sub_category
ORDER BY margin_pct;

-- name: segment_margin
SELECT segment,
       ROUND(SUM(sales))                          AS revenue,
       ROUND(100.0 * SUM(profit) / SUM(sales), 1) AS margin_pct
FROM o
GROUP BY segment
ORDER BY revenue DESC;

-- name: region_margin_yoy
-- Revenue growth compares the latest full year with the one before it.
WITH yrs AS (SELECT MAX(yr) AS last_yr FROM o)
SELECT region,
       ROUND(SUM(sales))                          AS revenue,
       ROUND(100.0 * SUM(profit) / SUM(sales), 1) AS margin_pct,
       ROUND(100.0 * (SUM(CASE WHEN yr = last_yr     THEN sales END)
                    / SUM(CASE WHEN yr = last_yr - 1 THEN sales END) - 1), 1) AS yoy_pct
FROM o, yrs
GROUP BY region
ORDER BY revenue DESC;

-- name: discount_bands
SELECT CASE WHEN discount = 0    THEN 'None'
            WHEN discount <= .10 THEN '1–10%'
            WHEN discount <= .20 THEN '11–20%'
            WHEN discount <= .40 THEN '21–40%'
            ELSE 'Over 40%' END                         AS band,
       COUNT(*)                                         AS lines,
       ROUND(SUM(profit))                               AS profit,
       ROUND(100.0 * SUM(profit) / SUM(sales), 1)       AS margin_pct
FROM o
GROUP BY band
ORDER BY MIN(discount);

-- name: over20_discount_summary
-- Order lines discounted by more than 20%.
SELECT COUNT(*)                                          AS lines,
       ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM o), 1) AS line_share_pct,
       ROUND(SUM(profit))                                AS profit,
       ROUND(100.0 * SUM(profit) / SUM(sales), 1)        AS margin_pct
FROM o
WHERE discount > 0.20;

-- name: top20_customer_share
WITH ranked AS (
  SELECT customer_id,
         SUM(sales) AS rev,
         ROW_NUMBER() OVER (ORDER BY SUM(sales) DESC) AS rn,
         COUNT(*) OVER () AS n
  FROM o GROUP BY customer_id
)
SELECT ROUND(100.0 * SUM(CASE WHEN rn <= CAST(n * 0.2 AS INTEGER) THEN rev END) / SUM(rev), 1) AS top20_share_pct
FROM ranked;

-- name: orders_per_customer
WITH c AS (SELECT customer_id, COUNT(DISTINCT order_id) AS n FROM o GROUP BY customer_id)
SELECT ROUND(AVG(n), 1)                   AS orders_per_customer,
       ROUND(100.0 * AVG(n > 1), 1)       AS repeat_rate_pct
FROM c;

-- name: cohort_retention
-- Annual acquisition cohorts (year of first order): % of each cohort that ordered in each later year.
-- The first cohort also holds customers who existed before the data starts.
WITH active AS (SELECT DISTINCT customer_id, yr FROM o),
first  AS (SELECT customer_id, MIN(yr) AS cohort FROM active GROUP BY customer_id),
size   AS (SELECT cohort, COUNT(*) AS cohort_size FROM first GROUP BY cohort),
act    AS (
  SELECT f.cohort, a.yr - f.cohort AS age, COUNT(*) AS n_active
  FROM active a JOIN first f USING (customer_id)
  GROUP BY f.cohort, age
)
SELECT s.cohort, s.cohort_size, a.age,
       ROUND(100.0 * a.n_active / s.cohort_size, 1) AS retention_pct
FROM act a JOIN size s USING (cohort)
ORDER BY s.cohort, a.age;
