/* Analytics queries for the star schema.
   T-SQL versions for Azure SQL Database. The local simulation runs the
   SQLite equivalents from src/load.py and saves results to
   data/gold/analytics_summary.json. Revenue = DELIVERED orders only. */

-- 1. Total delivered revenue and order count
SELECT COUNT(*) AS delivered_orders,
       SUM(total_amount) AS total_revenue,
       AVG(total_amount) AS avg_order_value
FROM dbo.fact_orders
WHERE status = 'DELIVERED';

-- 2. Cancellation rate
SELECT CAST(100.0 * SUM(CASE WHEN status = 'CANCELLED' THEN 1 ELSE 0 END)
            / COUNT(*) AS DECIMAL(5,2)) AS cancellation_rate_pct
FROM dbo.fact_orders;

-- 3. Revenue by city
SELECT r.city,
       COUNT(*) AS delivered_orders,
       SUM(f.total_amount) AS revenue
FROM dbo.fact_orders f
JOIN dbo.dim_restaurant r ON r.restaurant_id = f.restaurant_id
WHERE f.status = 'DELIVERED'
GROUP BY r.city
ORDER BY revenue DESC;

-- 4. Top 5 restaurants by revenue
SELECT TOP 5 r.restaurant_name, r.city, r.cuisine,
       COUNT(*) AS delivered_orders,
       SUM(f.total_amount) AS revenue
FROM dbo.fact_orders f
JOIN dbo.dim_restaurant r ON r.restaurant_id = f.restaurant_id
WHERE f.status = 'DELIVERED'
GROUP BY r.restaurant_name, r.city, r.cuisine
ORDER BY revenue DESC;

-- 5. Monthly revenue trend
SELECT d.year, d.month, d.month_name,
       COUNT(*) AS delivered_orders,
       SUM(f.total_amount) AS revenue
FROM dbo.fact_orders f
JOIN dbo.dim_date d ON d.date_key = f.date_key
WHERE f.status = 'DELIVERED'
GROUP BY d.year, d.month, d.month_name
ORDER BY d.year, d.month;

-- 6. Peak order hours
SELECT order_hour, COUNT(*) AS orders
FROM dbo.fact_orders
GROUP BY order_hour
ORDER BY orders DESC;

-- 7. Revenue share by payment method
SELECT payment_method,
       COUNT(*) AS delivered_orders,
       SUM(total_amount) AS revenue
FROM dbo.fact_orders
WHERE status = 'DELIVERED'
GROUP BY payment_method
ORDER BY revenue DESC;

-- 8. Weekend vs weekday orders
SELECT d.is_weekend, COUNT(*) AS orders,
       SUM(CASE WHEN f.status = 'DELIVERED' THEN f.total_amount ELSE 0 END) AS revenue
FROM dbo.fact_orders f
JOIN dbo.dim_date d ON d.date_key = f.date_key
GROUP BY d.is_weekend;
