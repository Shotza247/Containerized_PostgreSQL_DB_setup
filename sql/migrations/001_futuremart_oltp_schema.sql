-- FutureMart OLTP PostgreSQL schema - Phase 2 Task 3.4
-- Source: approved 13-entity logical ERD, split into domain schemas.
-- Run on an empty database (Docker runs it automatically on first start of an empty pgdata volume).
-- No DROP statements are included.
BEGIN;

CREATE SCHEMA party;      -- customer & loyalty
CREATE SCHEMA catalog;    -- products, categories, suppliers
CREATE SCHEMA inventory;  -- locations & stock levels
CREATE SCHEMA sales;      -- orders, order items, shipments
CREATE SCHEMA finance;    -- payments
CREATE SCHEMA audit;      -- shared audit helpers

-- Maintains updated_at on every UPDATE (attached to mutable tables below).
CREATE FUNCTION audit.set_updated_at() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at := CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

-- ---------------------------------------------------------------- party
CREATE TABLE party.customer (
    customer_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email         VARCHAR(320) NOT NULL,
    full_name     VARCHAR(200) NOT NULL,
    phone         VARCHAR(40),
    registered_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
-- Case-insensitive uniqueness for email.
CREATE UNIQUE INDEX uq_customer_email_lower ON party.customer (lower(email));

CREATE TABLE party.loyalty_account (
    loyalty_account_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id        BIGINT NOT NULL UNIQUE REFERENCES party.customer(customer_id),
    opted_in_at        TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    membership_status  VARCHAR(30) NOT NULL DEFAULT 'ACTIVE'
        CHECK (membership_status IN ('ACTIVE','SUSPENDED','CLOSED')),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- -------------------------------------------------------------- catalog
CREATE TABLE catalog.category (
    category_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    category_name VARCHAR(150) NOT NULL UNIQUE,
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE catalog.product (
    product_id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    category_id        BIGINT NOT NULL REFERENCES catalog.category(category_id),
    sku                VARCHAR(100) NOT NULL UNIQUE,
    product_name       VARCHAR(250) NOT NULL,
    current_list_price NUMERIC(14,2) NOT NULL CHECK (current_list_price >= 0),
    is_active          BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE catalog.supplier (
    supplier_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    supplier_name VARCHAR(200) NOT NULL,
    contact_email VARCHAR(320),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE catalog.product_supplier (
    product_supplier_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id            BIGINT NOT NULL REFERENCES catalog.product(product_id),
    supplier_id           BIGINT NOT NULL REFERENCES catalog.supplier(supplier_id),
    supplier_product_code VARCHAR(100),
    UNIQUE (product_id, supplier_id)
);

-- ------------------------------------------------------------ inventory
CREATE TABLE inventory.location (
    location_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    location_name VARCHAR(200) NOT NULL,
    location_type VARCHAR(20) NOT NULL CHECK (location_type IN ('STORE','WAREHOUSE')),
    country_code  CHAR(2) NOT NULL,
    timezone      VARCHAR(100) NOT NULL,
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE inventory.inventory (
    inventory_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id        BIGINT NOT NULL REFERENCES catalog.product(product_id),
    location_id       BIGINT NOT NULL REFERENCES inventory.location(location_id),
    quantity_on_hand  INTEGER NOT NULL DEFAULT 0 CHECK (quantity_on_hand >= 0),
    quantity_reserved INTEGER NOT NULL DEFAULT 0 CHECK (quantity_reserved >= 0),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (product_id, location_id),
    CHECK (quantity_reserved <= quantity_on_hand)
);

-- ---------------------------------------------------------------- sales
CREATE TABLE sales.customer_order (
    order_id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id        BIGINT REFERENCES party.customer(customer_id),            -- NULL for guests
    origin_location_id BIGINT REFERENCES inventory.location(location_id),        -- NULL for web/app
    purchase_channel   VARCHAR(10) NOT NULL CHECK (purchase_channel IN ('WEB','APP','STORE')),
    ordered_at         TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    order_status       VARCHAR(30) NOT NULL DEFAULT 'CREATED'
        CHECK (order_status IN ('CREATED','PENDING_PAYMENT','PAID','PROCESSING','SHIPPED','DELIVERED','CANCELLED','REFUNDED')),
    currency_code      CHAR(3) NOT NULL,
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT store_order_location_required CHECK (purchase_channel <> 'STORE' OR origin_location_id IS NOT NULL)
);

CREATE TABLE sales.order_item (
    order_item_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id           BIGINT NOT NULL REFERENCES sales.customer_order(order_id),
    product_id         BIGINT NOT NULL REFERENCES catalog.product(product_id),
    quantity           INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_at_sale NUMERIC(14,2) NOT NULL CHECK (unit_price_at_sale >= 0),
    discount_amount    NUMERIC(14,2) NOT NULL DEFAULT 0 CHECK (discount_amount >= 0),
    CONSTRAINT valid_line_discount CHECK (discount_amount <= quantity * unit_price_at_sale)
);

CREATE TABLE sales.shipment (
    shipment_id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id             BIGINT NOT NULL REFERENCES sales.customer_order(order_id),
    dispatch_location_id BIGINT NOT NULL REFERENCES inventory.location(location_id),
    shipment_status      VARCHAR(30) NOT NULL
        CHECK (shipment_status IN ('PENDING','DISPATCHED','IN_TRANSIT','DELIVERED','RETURNED','CANCELLED')),
    tracking_reference   VARCHAR(200),
    dispatched_at        TIMESTAMPTZ,
    delivered_at         TIMESTAMPTZ,
    updated_at           TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT shipment_dates_valid CHECK (delivered_at IS NULL OR dispatched_at IS NULL OR delivered_at >= dispatched_at)
);

-- -------------------------------------------------------------- finance
CREATE TABLE finance.payment (
    payment_id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id           BIGINT NOT NULL REFERENCES sales.customer_order(order_id),
    amount             NUMERIC(14,2) NOT NULL CHECK (amount > 0),
    currency_code      CHAR(3) NOT NULL,
    payment_status     VARCHAR(30) NOT NULL
        CHECK (payment_status IN ('PENDING','AUTHORIZED','CAPTURED','FAILED','VOIDED','REFUNDED')),
    payment_method     VARCHAR(50) NOT NULL,
    processed_at       TIMESTAMPTZ,
    provider_reference VARCHAR(200),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ---------------------------------------------------- party (loyalty ledger)
CREATE TABLE party.loyalty_transaction (
    loyalty_transaction_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    loyalty_account_id     BIGINT NOT NULL REFERENCES party.loyalty_account(loyalty_account_id),
    order_id               BIGINT REFERENCES sales.customer_order(order_id),     -- NULL for adjustments
    points_delta           INTEGER NOT NULL CHECK (points_delta <> 0),
    transaction_type       VARCHAR(30) NOT NULL
        CHECK (transaction_type IN ('EARN','REDEEM','ADJUSTMENT','EXPIRE')),
    occurred_at            TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- -------------------------------------------------------------- indexes
CREATE INDEX idx_customer_order_customer ON sales.customer_order(customer_id);
CREATE INDEX idx_customer_order_location ON sales.customer_order(origin_location_id);
CREATE INDEX idx_customer_order_active   ON sales.customer_order(ordered_at)
    WHERE order_status IN ('PENDING_PAYMENT','PROCESSING');
CREATE INDEX idx_product_category        ON catalog.product(category_id);
CREATE INDEX idx_order_item_order        ON sales.order_item(order_id);
CREATE INDEX idx_order_item_product      ON sales.order_item(product_id);
CREATE INDEX idx_payment_order           ON finance.payment(order_id);
CREATE INDEX idx_shipment_order          ON sales.shipment(order_id);
CREATE INDEX idx_shipment_location       ON sales.shipment(dispatch_location_id);
CREATE INDEX idx_inventory_location      ON inventory.inventory(location_id);
CREATE INDEX idx_product_supplier_supplier ON catalog.product_supplier(supplier_id);
CREATE INDEX idx_loyalty_transaction_account ON party.loyalty_transaction(loyalty_account_id);
CREATE INDEX idx_loyalty_transaction_order   ON party.loyalty_transaction(order_id);

-- ------------------------------------------------- updated_at triggers
DO $$
DECLARE
    t text;
BEGIN
    FOREACH t IN ARRAY ARRAY[
        'party.customer', 'party.loyalty_account',
        'catalog.category', 'catalog.product', 'catalog.supplier',
        'inventory.location', 'inventory.inventory',
        'sales.customer_order', 'sales.shipment',
        'finance.payment'
    ] LOOP
        EXECUTE format(
            'CREATE TRIGGER trg_set_updated_at BEFORE UPDATE ON %s
             FOR EACH ROW EXECUTE FUNCTION audit.set_updated_at()', t);
    END LOOP;
END;
$$;

COMMIT;

-- Validation queries (run after executing schema):
-- SELECT COUNT(*) FROM information_schema.tables
--   WHERE table_schema IN ('party','catalog','inventory','sales','finance','audit') AND table_type = 'BASE TABLE'; -- expected 13
-- SELECT table_schema, table_name, constraint_name, constraint_type
--   FROM information_schema.table_constraints
--   WHERE table_schema IN ('party','catalog','inventory','sales','finance','audit') ORDER BY 1, 2;
-- Business rules requiring application/transaction workflow: order must contain at least one item before
-- confirmation; payment totals/currencies must reconcile with order; stock reservations must be atomic
-- (SELECT ... FOR UPDATE); loyalty award must match account owner.
