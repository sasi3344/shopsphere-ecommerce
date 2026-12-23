-- ============================================================================
-- ShopSphere E-Commerce Central Database - Stage 05
-- Script 04: Business Intelligence & Analytical SQL Queries (MySQL 8)
-- Note: Revenue queries deduplicate at Order grain to avoid double-counting
--       when joining Payments or Deliveries.
-- ============================================================================

USE ShopSphere_Ecommerce_DB;

-- 1. Total website orders
SELECT COUNT(DISTINCT order_id) AS total_website_orders
FROM Orders
WHERE source_system = 'WEBSITE';

-- 2. Total mobile application orders
SELECT COUNT(DISTINCT order_id) AS total_mobile_orders
FROM Orders
WHERE source_system = 'MOBILE';

-- 3. Total orders (with website vs mobile share)
SELECT
    source_system,
    COUNT(DISTINCT order_id) AS order_count,
    ROUND(100.0 * COUNT(DISTINCT order_id) / SUM(COUNT(DISTINCT order_id)) OVER (), 2) AS share_pct
FROM Orders
GROUP BY source_system
UNION ALL
SELECT 'TOTAL', COUNT(DISTINCT order_id), 100.00
FROM Orders;

-- 4. Total revenue (gross order value & realized revenue excluding CANCELLED/RETURNED)
SELECT
    COUNT(DISTINCT order_id) AS total_orders,
    ROUND(SUM(order_amount), 2) AS gross_order_value,
    ROUND(SUM(CASE WHEN order_status NOT IN ('CANCELLED', 'RETURNED') THEN order_amount ELSE 0 END), 2) AS net_valid_revenue,
    ROUND(AVG(CASE WHEN order_status NOT IN ('CANCELLED', 'RETURNED') THEN order_amount END), 2) AS avg_order_value
FROM Orders;

-- 5. Sales by product category
SELECT
    p.category,
    COUNT(DISTINCT o.order_id) AS total_orders,
    SUM(oi.quantity) AS units_sold,
    ROUND(SUM(oi.line_total), 2) AS category_revenue
FROM Order_Items oi
INNER JOIN Orders o ON oi.order_id = o.order_id
INNER JOIN Products p ON oi.product_id = p.product_id
WHERE o.order_status NOT IN ('CANCELLED', 'RETURNED')
GROUP BY p.category
ORDER BY category_revenue DESC;

-- 6. Top 10 selling products (by revenue)
SELECT
    p.product_id,
    p.product_name,
    p.category,
    p.brand,
    SUM(oi.quantity) AS units_sold,
    COUNT(DISTINCT o.order_id) AS order_count,
    ROUND(SUM(oi.line_total), 2) AS total_revenue
FROM Order_Items oi
INNER JOIN Orders o ON oi.order_id = o.order_id
INNER JOIN Products p ON oi.product_id = p.product_id
WHERE o.order_status NOT IN ('CANCELLED', 'RETURNED')
GROUP BY p.product_id, p.product_name, p.category, p.brand
ORDER BY total_revenue DESC
LIMIT 10;

-- 7. Top 10 customers by purchase value
SELECT
    c.customer_id,
    c.customer_name,
    c.city,
    COUNT(DISTINCT o.order_id) AS total_orders,
    ROUND(SUM(o.order_amount), 2) AS total_purchase_value
FROM Orders o
INNER JOIN Customers c ON o.customer_id = c.customer_id
WHERE o.order_status NOT IN ('CANCELLED', 'RETURNED')
GROUP BY c.customer_id, c.customer_name, c.city
ORDER BY total_purchase_value DESC
LIMIT 10;

-- 8. Daily revenue
SELECT
    order_date,
    COUNT(DISTINCT order_id) AS order_count,
    ROUND(SUM(order_amount), 2) AS daily_revenue
FROM Orders
WHERE order_status NOT IN ('CANCELLED', 'RETURNED')
GROUP BY order_date
ORDER BY order_date;

-- 9. Monthly revenue (MySQL 8 DATE_FORMAT)
SELECT
    DATE_FORMAT(order_date, '%Y-%m') AS revenue_month,
    COUNT(DISTINCT order_id) AS total_orders,
    ROUND(SUM(CASE WHEN source_system = 'WEBSITE' THEN order_amount ELSE 0 END), 2) AS website_revenue,
    ROUND(SUM(CASE WHEN source_system = 'MOBILE' THEN order_amount ELSE 0 END), 2) AS mobile_revenue,
    ROUND(SUM(order_amount), 2) AS total_revenue
FROM Orders
WHERE order_status NOT IN ('CANCELLED', 'RETURNED')
GROUP BY DATE_FORMAT(order_date, '%Y-%m')
ORDER BY revenue_month;

-- 10. Payment method summary
SELECT
    payment_method,
    COUNT(payment_id) AS transaction_count,
    SUM(CASE WHEN payment_status = 'SUCCESS' THEN 1 ELSE 0 END) AS successful_txns,
    SUM(CASE WHEN payment_status = 'FAILED' THEN 1 ELSE 0 END) AS failed_txns,
    ROUND(SUM(CASE WHEN payment_status = 'SUCCESS' THEN payment_amount ELSE 0 END), 2) AS successful_amount
FROM Payments
GROUP BY payment_method
ORDER BY successful_amount DESC;

-- 11. Failed payment report
SELECT
    pm.payment_id,
    pm.order_id,
    o.source_system,
    c.customer_name,
    c.city,
    pm.payment_date,
    pm.payment_method,
    pm.payment_amount,
    o.order_status
FROM Payments pm
INNER JOIN Orders o ON pm.order_id = o.order_id
INNER JOIN Customers c ON o.customer_id = c.customer_id
WHERE pm.payment_status = 'FAILED'
ORDER BY pm.payment_date DESC;

-- 12. Cancelled orders
SELECT
    o.order_id,
    o.source_system,
    o.customer_id,
    c.customer_name,
    c.city,
    o.order_date,
    o.order_amount,
    COALESCE(pm.payment_status, 'NO_PAYMENT') AS payment_status
FROM Orders o
INNER JOIN Customers c ON o.customer_id = c.customer_id
LEFT JOIN (
    SELECT order_id, MAX(CASE WHEN payment_status = 'SUCCESS' THEN 'SUCCESS' ELSE payment_status END) AS payment_status
    FROM Payments
    GROUP BY order_id
) pm ON o.order_id = pm.order_id
WHERE o.order_status = 'CANCELLED'
ORDER BY o.order_date DESC;

-- 13. Orders pending delivery
SELECT
    o.order_id,
    o.source_system,
    c.customer_name,
    c.city,
    o.order_date,
    o.order_amount,
    o.order_status,
    COALESCE(d.delivery_status, 'NO_DELIVERY_RECORD') AS delivery_status
FROM Orders o
INNER JOIN Customers c ON o.customer_id = c.customer_id
LEFT JOIN (
    SELECT order_id, MAX(delivery_status) AS delivery_status
    FROM Deliveries
    GROUP BY order_id
) d ON o.order_id = d.order_id
WHERE o.order_status NOT IN ('DELIVERED', 'CANCELLED', 'RETURNED')
  AND COALESCE(d.delivery_status, 'NO_DELIVERY_RECORD') NOT IN ('DELIVERED', 'RETURNED', 'CANCELLED')
ORDER BY o.order_date;

-- 14. Delivered versus returned orders
SELECT
    o.order_status,
    COUNT(DISTINCT o.order_id) AS order_count,
    ROUND(SUM(o.order_amount), 2) AS total_value,
    ROUND(100.0 * COUNT(DISTINCT o.order_id) /
        NULLIF(SUM(COUNT(DISTINCT o.order_id)) OVER (), 0), 2) AS pct_of_subset
FROM Orders o
WHERE o.order_status IN ('DELIVERED', 'RETURNED')
GROUP BY o.order_status;

-- 15. City-wise customer and sales summary
SELECT
    c.city,
    COUNT(DISTINCT c.customer_id) AS registered_customers,
    COUNT(DISTINCT CASE WHEN o.order_status NOT IN ('CANCELLED', 'RETURNED') THEN o.order_id END) AS valid_orders,
    ROUND(COALESCE(SUM(CASE WHEN o.order_status NOT IN ('CANCELLED', 'RETURNED') THEN o.order_amount END), 0), 2) AS city_revenue
FROM Customers c
LEFT JOIN Orders o ON c.customer_id = o.customer_id
GROUP BY c.city
ORDER BY city_revenue DESC;

-- 16. Products with low stock (<= 20 units) but high sales
SELECT
    p.product_id,
    p.product_name,
    p.category,
    p.stock_quantity,
    COALESCE(SUM(oi.quantity), 0) AS total_units_sold,
    ROUND(COALESCE(SUM(oi.line_total), 0), 2) AS total_revenue
FROM Products p
INNER JOIN Order_Items oi ON p.product_id = oi.product_id
INNER JOIN Orders o ON oi.order_id = o.order_id
WHERE o.order_status NOT IN ('CANCELLED', 'RETURNED')
  AND p.stock_quantity <= 20
GROUP BY p.product_id, p.product_name, p.category, p.stock_quantity
ORDER BY total_units_sold DESC, p.stock_quantity ASC;

-- 17. Repeat customers (>= 2 valid orders)
SELECT
    c.customer_id,
    c.customer_name,
    c.city,
    COUNT(DISTINCT o.order_id) AS order_count,
    MIN(o.order_date) AS first_order_date,
    MAX(o.order_date) AS latest_order_date,
    ROUND(SUM(o.order_amount), 2) AS lifetime_spend
FROM Customers c
INNER JOIN Orders o ON c.customer_id = o.customer_id
WHERE o.order_status NOT IN ('CANCELLED', 'RETURNED')
GROUP BY c.customer_id, c.customer_name, c.city
HAVING COUNT(DISTINCT o.order_id) >= 2
ORDER BY order_count DESC, lifetime_spend DESC;

-- 18. Orders with payment amount mismatches (successful payments only)
SELECT
    o.order_id,
    o.source_system,
    o.order_date,
    o.order_amount AS expected_order_amount,
    pm.payment_id,
    pm.payment_amount AS actual_payment_amount,
    ROUND(pm.payment_amount - o.order_amount, 2) AS variance_amount,
    pm.payment_method,
    pm.payment_status
FROM Orders o
INNER JOIN Payments pm ON o.order_id = pm.order_id
WHERE pm.payment_status = 'SUCCESS'
  AND ABS(pm.payment_amount - o.order_amount) > 0.01
ORDER BY ABS(pm.payment_amount - o.order_amount) DESC;
