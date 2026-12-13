-- Brightleaf Coffee Co. — SQL version of the analysis (SQLite dialect; window functions need SQLite 3.25+).
-- Table: orders(order_id, order_date, customer_id, region, channel, category, product, units, unit_price, discount, unit_cost)
-- Each query is preceded by a "-- name: <id>" marker so sql/run_sql.py can run and check them.
--
-- Definitions: revenue = units * unit_price * (1 - discount); profit = revenue - units * unit_cost.
-- A view keeps those definitions in one place.

-- name: setup
DROP VIEW IF EXISTS o;
CREATE VIEW o AS
SELECT *,
       units * unit_price * (1 - discount)                  AS revenue,
       units * unit_price * (1 - discount) - units * unit_cost AS profit,
       units * unit_price                                   AS gross_sales,
       CAST(substr(order_date, 1, 4) AS INTEGER)            AS yr,
       CAST(substr(order_date, 6, 2) AS INTEGER)            AS mth
FROM orders;

-- name: kpis_by_year
SELECT yr,
       ROUND(SUM(revenue))                          AS revenue,
       ROUND(SUM(profit))                           AS profit,
       COUNT(DISTINCT order_id)                     AS orders,
       COUNT(DISTINCT customer_id)                  AS customers,
       ROUND(SUM(revenue) / COUNT(DISTINCT order_id), 2) AS aov,
       ROUND(100.0 * SUM(profit) / SUM(revenue), 1) AS margin_pct
FROM o
GROUP BY yr
ORDER BY yr;

-- name: monthly_trend
SELECT substr(order_date, 1, 7)  AS month,
       ROUND(SUM(revenue))       AS revenue,
       ROUND(SUM(profit))        AS profit,
       COUNT(DISTINCT order_id)  AS orders
FROM o
GROUP BY month
ORDER BY month;

-- name: category_margin
SELECT category,
       ROUND(SUM(revenue))                              AS revenue,
       ROUND(100.0 * SUM(profit) / SUM(revenue), 1)     AS margin_pct,
       ROUND(100.0 * (1 - SUM(revenue) / SUM(gross_sales)), 1) AS avg_discount_pct
FROM o
GROUP BY category
ORDER BY revenue DESC;

-- name: channel_margin_and_repeat
WITH cust AS (            -- orders per customer per channel
  SELECT channel, customer_id, COUNT(DISTINCT order_id) AS n_orders
  FROM o GROUP BY channel, customer_id
),
rep AS (
  SELECT channel, ROUND(100.0 * AVG(n_orders > 1), 1) AS repeat_rate_pct
  FROM cust GROUP BY channel
),
fin AS (
  SELECT channel,
         ROUND(SUM(revenue))                          AS revenue,
         ROUND(100.0 * SUM(profit) / SUM(revenue), 1) AS margin_pct,
         ROUND(100.0 * (1 - SUM(revenue) / SUM(gross_sales)), 1) AS avg_discount_pct
  FROM o GROUP BY channel
)
SELECT f.channel, f.revenue, f.margin_pct, f.avg_discount_pct, r.repeat_rate_pct
FROM fin f JOIN rep r USING (channel)
ORDER BY f.revenue DESC;

-- name: discount_bands
SELECT CASE WHEN discount <= 0.05 THEN '0-5%'
            WHEN discount <= 0.10 THEN '5-10%'
            WHEN discount <= 0.20 THEN '10-20%'
            ELSE '20%+' END                             AS band,
       ROUND(100.0 * SUM(profit) / SUM(revenue), 1)     AS margin_pct,
       ROUND(100.0 * SUM(revenue) / (SELECT SUM(revenue) FROM o), 1) AS revenue_share_pct
FROM o
GROUP BY band
ORDER BY MIN(discount);

-- name: holiday_vs_rest_margin
SELECT category,
       ROUND(100.0 * SUM(CASE WHEN mth >= 11 THEN profit  END) / SUM(CASE WHEN mth >= 11 THEN revenue END), 1) AS holiday_margin_pct,
       ROUND(100.0 * SUM(CASE WHEN mth <  11 THEN profit  END) / SUM(CASE WHEN mth <  11 THEN revenue END), 1) AS rest_margin_pct
FROM o
GROUP BY category
ORDER BY category;

-- name: region_yoy
SELECT region,
       ROUND(SUM(CASE WHEN yr = 2024 THEN revenue END)) AS rev_2024,
       ROUND(SUM(CASE WHEN yr = 2025 THEN revenue END)) AS rev_2025,
       ROUND(100.0 * (SUM(CASE WHEN yr = 2025 THEN revenue END)
                    / SUM(CASE WHEN yr = 2024 THEN revenue END) - 1), 1) AS yoy_pct
FROM o
GROUP BY region
ORDER BY yoy_pct DESC;

-- name: top20_customer_share
WITH ranked AS (
  SELECT customer_id,
         SUM(revenue) AS rev,
         ROW_NUMBER() OVER (ORDER BY SUM(revenue) DESC) AS rn,
         COUNT(*) OVER () AS n
  FROM o GROUP BY customer_id
)
SELECT ROUND(100.0 * SUM(CASE WHEN rn <= CAST(n * 0.2 AS INTEGER) THEN rev END) / SUM(rev), 1) AS top20_share_pct
FROM ranked;

-- name: overall_repeat_rate
WITH c AS (SELECT customer_id, COUNT(DISTINCT order_id) AS n FROM o GROUP BY customer_id)
SELECT ROUND(100.0 * AVG(n > 1), 1) AS repeat_rate_pct FROM c;

-- name: cohort_retention
-- Quarterly acquisition cohorts: % of each cohort that ordered in each later quarter (Q+0 .. Q+7).
WITH oq AS (               -- one row per customer-quarter of activity; q = absolute quarter index
  SELECT DISTINCT customer_id, yr * 4 + (mth - 1) / 3 AS q FROM o
),
first AS (SELECT customer_id, MIN(q) AS cohort_q FROM oq GROUP BY customer_id),
size AS (SELECT cohort_q, COUNT(*) AS cohort_size FROM first GROUP BY cohort_q),
act AS (
  SELECT f.cohort_q, oq.q - f.cohort_q AS age, COUNT(DISTINCT oq.customer_id) AS active
  FROM oq JOIN first f USING (customer_id)
  GROUP BY f.cohort_q, age
),
last AS (SELECT MAX(q) AS last_q FROM oq)
SELECT (s.cohort_q / 4) || 'Q' || (s.cohort_q % 4 + 1) AS cohort,
       s.cohort_size,
       a.age,
       ROUND(100.0 * a.active / s.cohort_size, 1)      AS retention_pct
FROM act a
JOIN size s USING (cohort_q), last
WHERE a.age BETWEEN 0 AND 7 AND s.cohort_q + a.age <= last.last_q
ORDER BY s.cohort_q, a.age;
