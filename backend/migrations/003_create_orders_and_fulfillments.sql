-- Apply after 002 on the reviewed target:
-- psql -v ON_ERROR_STOP=1 -1 -f migrations/003_create_orders_and_fulfillments.sql

CREATE TABLE orders (
    id SERIAL PRIMARY KEY,
    buyer_id INTEGER NOT NULL REFERENCES users (id),
    idempotency_key VARCHAR(128) NOT NULL,
    request_hash VARCHAR(64) NOT NULL,
    total_price NUMERIC(14, 2) NOT NULL,
    currency CHAR(3) NOT NULL,
    payment_method VARCHAR(30) NOT NULL,
    payment_status VARCHAR(30) NOT NULL DEFAULT 'NOT_PAID',
    recipient_name VARCHAR(150) NOT NULL,
    phone VARCHAR(30) NOT NULL,
    address_line_1 VARCHAR(255) NOT NULL,
    address_line_2 VARCHAR(255),
    city VARCHAR(100) NOT NULL,
    postal_code VARCHAR(30) NOT NULL,
    country VARCHAR(100) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_orders_buyer_key UNIQUE (buyer_id, idempotency_key),
    CONSTRAINT ck_orders_total_nonnegative CHECK (total_price >= 0),
    CONSTRAINT ck_orders_payment_method CHECK (payment_method = 'TEST_PAYMENT'),
    CONSTRAINT ck_orders_payment_status CHECK (payment_status IN ('NOT_PAID', 'TEST_CONFIRMED'))
);

CREATE INDEX ix_orders_buyer_created ON orders (buyer_id, created_at, id);

CREATE TABLE order_fulfillments (
    id SERIAL PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders (id),
    seller_id INTEGER NOT NULL REFERENCES users (id),
    subtotal NUMERIC(14, 2) NOT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'PENDING',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    cancelled_at TIMESTAMPTZ,
    CONSTRAINT uq_order_fulfillments_order_seller UNIQUE (order_id, seller_id),
    CONSTRAINT ck_order_fulfillments_subtotal_nonnegative CHECK (subtotal >= 0),
    CONSTRAINT ck_order_fulfillments_status
        CHECK (status IN ('PENDING', 'CONFIRMED', 'PROCESSING', 'SHIPPED', 'DELIVERED', 'CANCELLED')),
    CONSTRAINT ck_order_fulfillments_cancelled_at CHECK ((status = 'CANCELLED') = (cancelled_at IS NOT NULL))
);

CREATE INDEX ix_order_fulfillments_seller_created ON order_fulfillments (seller_id, created_at, id);
CREATE INDEX ix_order_fulfillments_seller_status ON order_fulfillments (seller_id, status);

CREATE TABLE order_items (
    id SERIAL PRIMARY KEY,
    fulfillment_id INTEGER NOT NULL REFERENCES order_fulfillments (id),
    product_id INTEGER NOT NULL REFERENCES products (id),
    product_name VARCHAR(255) NOT NULL,
    pack_size VARCHAR(100) NOT NULL,
    unit_price NUMERIC(14, 2) NOT NULL,
    quantity INTEGER NOT NULL,
    subtotal NUMERIC(14, 2) NOT NULL,
    CONSTRAINT uq_order_items_fulfillment_product UNIQUE (fulfillment_id, product_id),
    CONSTRAINT ck_order_items_quantity_positive CHECK (quantity > 0),
    CONSTRAINT ck_order_items_price_positive CHECK (unit_price > 0),
    CONSTRAINT ck_order_items_subtotal CHECK (subtotal = unit_price * quantity)
);

CREATE INDEX ix_order_items_product_id ON order_items (product_id);
