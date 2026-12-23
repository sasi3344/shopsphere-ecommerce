-- ============================================================================
-- ShopSphere E-Commerce Central Database - Stage 04
-- Script 03: Performance Indexes for Analytics & Reconciliation Queries
-- ============================================================================

USE ShopSphere_Ecommerce_DB;

-- Customers indexes
CREATE INDEX idx_customers_mobile ON Customers (mobile_number);
CREATE INDEX idx_customers_city   ON Customers (city);

-- Products indexes
CREATE INDEX idx_products_category ON Products (category);
CREATE INDEX idx_products_brand    ON Products (brand);
CREATE INDEX idx_products_stock    ON Products (stock_quantity);

-- Orders indexes
CREATE INDEX idx_orders_customer      ON Orders (customer_id);
CREATE INDEX idx_orders_date          ON Orders (order_date);
CREATE INDEX idx_orders_status        ON Orders (order_status);
CREATE INDEX idx_orders_source_date   ON Orders (source_system, order_date);

-- Order_Items indexes
CREATE INDEX idx_order_items_order   ON Order_Items (order_id);
CREATE INDEX idx_order_items_product ON Order_Items (product_id);

-- Payments indexes
CREATE INDEX idx_payments_order   ON Payments (order_id);
CREATE INDEX idx_payments_status  ON Payments (payment_status);
CREATE INDEX idx_payments_method  ON Payments (payment_method);
CREATE INDEX idx_payments_date    ON Payments (payment_date);
CREATE INDEX idx_payments_flag    ON Payments (payment_validation_flag);

-- Deliveries indexes
CREATE INDEX idx_deliveries_order   ON Deliveries (order_id);
CREATE INDEX idx_deliveries_status  ON Deliveries (delivery_status);
CREATE INDEX idx_deliveries_courier ON Deliveries (courier_partner);
