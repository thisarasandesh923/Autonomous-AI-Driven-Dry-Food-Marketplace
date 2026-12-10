-- Verify the target database and apply migration 001 first. Run in one transaction:
-- psql -v ON_ERROR_STOP=1 -1 -f migrations/002_add_product_availability.sql

ALTER TABLE products
    ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT TRUE;
