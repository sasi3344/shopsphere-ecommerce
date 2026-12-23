-- ============================================================================
-- ShopSphere E-Commerce Central Database - Stage 04
-- Script 02: Create Normalized Tables with Primary & Foreign Key Constraints
-- Engine: InnoDB (ACID compliant, FK enforced) | Charset: utf8mb4
-- ============================================================================

USE ShopSphere_Ecommerce_DB;

-- 1. Customers Master Table
CREATE TABLE IF NOT EXISTS Customers (
    customer_id        VARCHAR(20)  NOT NULL,
    customer_name      VARCHAR(120) NOT NULL,
    email              VARCHAR(150) NULL,
    mobile_number      VARCHAR(15)  NULL,
    city               VARCHAR(80)  NOT NULL DEFAULT 'Unknown',
    registration_date  DATE         NULL,
    mobile_valid       TINYINT(1)   NOT NULL DEFAULT 1,
    email_valid        TINYINT(1)   NOT NULL DEFAULT 1,
    data_quality_flag  VARCHAR(40)  NOT NULL DEFAULT 'VALID',
    source_system      VARCHAR(30)  NOT NULL DEFAULT 'CUSTOMER_MASTER',
    created_at         TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at         TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (customer_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. Products Master Table
CREATE TABLE IF NOT EXISTS Products (
    product_id      VARCHAR(20)    NOT NULL,
    product_name    VARCHAR(180)   NOT NULL,
    category        VARCHAR(80)    NOT NULL,
    brand           VARCHAR(80)    NOT NULL DEFAULT 'Unbranded',
    unit_price      DECIMAL(12, 2) NOT NULL CHECK (unit_price > 0),
    stock_quantity  INT            NOT NULL DEFAULT 0 CHECK (stock_quantity >= 0),
    source_system   VARCHAR(30)    NOT NULL DEFAULT 'PRODUCT_MASTER',
    created_at      TIMESTAMP      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMP      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (product_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Orders Header Table (Unified Website + Mobile Orders)
CREATE TABLE IF NOT EXISTS Orders (
    order_id          VARCHAR(30)    NOT NULL,
    source_system     ENUM('WEBSITE', 'MOBILE') NOT NULL,
    source_order_id   VARCHAR(30)    NOT NULL,
    customer_id       VARCHAR(20)    NOT NULL,
    order_date        DATE           NOT NULL,
    order_amount      DECIMAL(12, 2) NOT NULL CHECK (order_amount > 0),
    order_status      VARCHAR(30)    NOT NULL,
    order_status_raw  VARCHAR(40)    NULL,
    created_at        TIMESTAMP      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at        TIMESTAMP      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (order_id),
    UNIQUE KEY uq_source_order (source_system, source_order_id),
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES Customers (customer_id)
        ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. Order_Items Detail Table (Line-item granularity)
CREATE TABLE IF NOT EXISTS Order_Items (
    order_item_id        VARCHAR(20)    NOT NULL,
    order_id             VARCHAR(30)    NOT NULL,
    product_id           VARCHAR(20)    NOT NULL,
    source_product_code  VARCHAR(30)    NOT NULL,
    quantity             INT            NOT NULL CHECK (quantity > 0),
    unit_price           DECIMAL(12, 2) NOT NULL CHECK (unit_price > 0),
    line_total           DECIMAL(12, 2) NOT NULL CHECK (line_total > 0),
    PRIMARY KEY (order_item_id),
    UNIQUE KEY uq_order_product (order_id, product_id),
    CONSTRAINT fk_order_items_order
        FOREIGN KEY (order_id) REFERENCES Orders (order_id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_order_items_product
        FOREIGN KEY (product_id) REFERENCES Products (product_id)
        ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. Payments Table (FK-linked transactions; orphan payments quarantined separately)
CREATE TABLE IF NOT EXISTS Payments (
    payment_id               VARCHAR(25)    NOT NULL,
    order_id                 VARCHAR(30)    NOT NULL,
    order_reference_raw      VARCHAR(30)    NOT NULL,
    payment_date             DATE           NULL,
    payment_method           VARCHAR(40)    NOT NULL,
    payment_amount           DECIMAL(12, 2) NOT NULL CHECK (payment_amount >= 0),
    payment_status           VARCHAR(30)    NOT NULL,
    expected_order_amount    DECIMAL(12, 2) NULL,
    amount_diff              DECIMAL(12, 2) NULL,
    payment_validation_flag  VARCHAR(40)    NOT NULL DEFAULT 'OK',
    created_at               TIMESTAMP      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (payment_id),
    CONSTRAINT fk_payments_order
        FOREIGN KEY (order_id) REFERENCES Orders (order_id)
        ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. Deliveries Table (FK-linked shipments; orphan deliveries quarantined separately)
CREATE TABLE IF NOT EXISTS Deliveries (
    delivery_id          VARCHAR(25)  NOT NULL,
    order_id             VARCHAR(30)  NOT NULL,
    order_reference_raw  VARCHAR(30)  NOT NULL,
    courier_partner      VARCHAR(80)  NOT NULL,
    dispatch_date        DATE         NULL,
    delivery_date        DATE         NULL,
    delivery_status      VARCHAR(30)  NOT NULL,
    created_at           TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (delivery_id),
    CONSTRAINT fk_deliveries_order
        FOREIGN KEY (order_id) REFERENCES Orders (order_id)
        ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
