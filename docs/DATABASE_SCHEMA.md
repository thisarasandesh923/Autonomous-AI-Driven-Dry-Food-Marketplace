# DryLeaf - Database Schema and Data Integrity

## 1. Purpose

Define the shared PostgreSQL database architecture
for the DryLeaf Sprint 2 marketplace MVP.

This document distinguishes existing database
models from proposed Sprint 2 additions.

Inspect actual SQLAlchemy models and migrations
before implementing any database changes.

Do not recreate, reset or replace the database.

## 2. Database Technology

- Database: PostgreSQL
- ORM: SQLAlchemy
- Backend: FastAPI
- Validation: Pydantic
- Migration strategy: Version-controlled SQL migrations

Preserve the existing database configuration.

Never commit database credentials or .env files.

## 3. Existing Database Models

The reviewed repository contains:

backend/app/models/user.py
backend/app/models/product.py
backend/app/models/cart_item.py

Existing migration:

backend/migrations/001_create_products_and_cart_items.sql

Review actual column definitions, constraints and
relationships before extending these models.

Do not introduce duplicate models.

## 4. Users Table

Status: Existing

Purpose:
Store buyer and seller accounts.

Existing conceptual fields:

| Field | Purpose |
|---|---|
| id | Primary key |
| name | User's name |
| email | Unique email address |
| hashed_password | Secure password hash |
| role | Buyer or seller role |

Rules:

- Preserve existing primary key types.
- Preserve existing authentication functionality.
- Email uniqueness must be enforced.
- Passwords must never be stored as plain text.
- Password hashes must never appear in API responses.
- Authenticated identity determines resource ownership.
- Do not add authentication changes unnecessarily.

## 5. Products Table

Status: Existing. Migration 002 adds availability.

Purpose:
Store seller-owned marketplace products.

Existing conceptual fields:

| Field | Purpose |
|---|---|
| id | Primary key |
| seller_id | Foreign key to users |
| name | Product name |
| description | Product description |
| category | Product category |
| pack_size | Package size |
| price | Required positive NUMERIC(12, 2) amount; no product currency column |
| stock_quantity | Required non-negative integer stock |
| image_url | Optional image URL, VARCHAR(2048) |
| origin | Required product origin, VARCHAR(100); the API requires non-empty trimmed text |
| ingredients | Optional ingredient text |
| allergens | Optional allergen text |
| packaging | Optional packaging text |
| shelf_life | Optional shelf-life text, VARCHAR(100) |
| storage_instructions | Optional storage instructions text |

Availability field (migration 002):

| Field | Type | Default |
|---|---|---|
| is_active | Boolean, NOT NULL | true |

Existing products become active when migration 002 runs. New products
default to active. The seller availability write endpoint and buyer
catalogue filtering are not implemented by this migration.

Rules:

- Seller ID must reference an existing user.
- Application authorization must enforce seller role.
- Only the owner may modify a product.
- Price must be greater than zero.
- Stock quantity must not be negative.
- Inactive products cannot be added to carts
  or purchased.
- Existing product records must be preserved.
- Historical order records must remain accessible.
- Do not introduce product variants in Sprint 2
  without explicit team approval.

Use the existing price precision unless a
coordinated migration requires a change.

## 6. Cart Items Table

Status: Existing, extend behavior as required.

Purpose:
Store products selected by authenticated buyers.

Existing conceptual fields:

| Field | Purpose |
|---|---|
| id | Primary key |
| buyer_id | Foreign key to users |
| product_id | Foreign key to products |
| quantity | Selected quantity |

Required integrity rules:

- Quantity must be a positive integer.
- A buyer must not have duplicate cart rows
  for the same product.
- Enforce uniqueness of buyer_id and product_id.
- Buyers may access only their own cart items.
- Current prices must come from product records.
- Adding items to a cart does not reserve stock.
- Cart quantities must be revalidated at checkout.
- Inactive or unavailable cart products must
  prevent checkout until corrected.

Reuse existing cart constraints where available.

Do not duplicate existing database constraints.

## 7. Orders Table

Status: Proposed new table.

Purpose:
Represent a single checkout by a buyer.

One order may contain products from multiple sellers.

Proposed schema:

| Field | Type | Constraint |
|---|---|---|
| id | Integer | Primary key |
| buyer_id | Integer | FK to users, required |
| idempotency_key | VARCHAR(128) | Required |
| request_hash | VARCHAR(64) | Required |
| total_price | NUMERIC(14,2) | Non-negative |
| currency | CHAR(3) | Required |
| payment_method | VARCHAR(30) | Required |
| payment_status | VARCHAR(30) | Required |
| recipient_name | VARCHAR(150) | Required |
| phone | VARCHAR(30) | Required |
| address_line_1 | VARCHAR(255) | Required |
| address_line_2 | VARCHAR(255) | Nullable |
| city | VARCHAR(100) | Required |
| postal_code | VARCHAR(30) | Required |
| country | VARCHAR(100) | Required |
| created_at | TIMESTAMPTZ | Required |

Required constraints:

- Foreign key buyer_id references users.id.
- Unique combination of buyer_id and idempotency_key.
- total_price must be non-negative.
- Payment status must use supported values.
- Required delivery fields must be validated.

The request_hash represents the normalized
checkout request for idempotency validation.

Repeated requests with the same buyer and
idempotency key must return the existing order.

Reusing the same key with different request
information must return a conflict.

The parent order status should be derived
from its seller fulfillment records.

Avoid storing a duplicate aggregate status
that can become inconsistent.

## 8. Order Fulfillments Table

Status: Proposed new table.

Purpose:
Represent the seller-specific portion of
a multi-vendor customer order.

Proposed table name:

order_fulfillments

Proposed schema:

| Field | Type | Constraint |
|---|---|---|
| id | Integer | Primary key |
| order_id | Integer | FK to orders |
| seller_id | Integer | FK to users |
| subtotal | NUMERIC(14,2) | Non-negative |
| status | VARCHAR(30) | Required |
| created_at | TIMESTAMPTZ | Required |
| updated_at | TIMESTAMPTZ | Required |
| cancelled_at | TIMESTAMPTZ | Nullable |

Required constraints:

- order_id references orders.id.
- seller_id references users.id.
- Unique combination of order_id and seller_id.
- subtotal must be non-negative.
- status must use permitted values.

Each seller may access only their own fulfillment.

The fulfillment subtotal represents the original
purchase subtotal for that seller.

Do not overwrite historical purchase amounts
when fulfillment status changes.

## 9. Order Items Table

Status: Proposed new table.

Purpose:
Store purchased product information and
purchase-time price snapshots.

Proposed schema:

| Field | Type | Constraint |
|---|---|---|
| id | Integer | Primary key |
| fulfillment_id | Integer | FK to order_fulfillments |
| product_id | Integer | FK to products |
| product_name | VARCHAR(255) | Required |
| pack_size | VARCHAR(100) | Required |
| unit_price | NUMERIC(14,2) | Positive |
| quantity | Integer | Positive |
| subtotal | NUMERIC(14,2) | Non-negative |

Required constraints:

- fulfillment_id references order_fulfillments.id.
- product_id references products.id.
- quantity must be greater than zero.
- unit_price must be greater than zero.
- subtotal must equal unit_price multiplied by quantity.

Product name, pack size and unit price are
purchase-time snapshots.

Changing a product after purchase must not
change the historical order information.

Order items must belong to the same seller
as their associated fulfillment.

Enforce this relationship through backend
transaction validation.

Do not physically delete products referenced
by historical orders.

## 10. Database Relationships

Users to Products:
One seller can own many products.

Users to Cart Items:
One buyer can own many cart items.

Products to Cart Items:
One product can appear in many buyer carts.

Users to Orders:
One buyer can create many orders.

Orders to Order Fulfillments:
One order can contain many seller fulfillments.

Users to Order Fulfillments:
One seller can receive many fulfillments.

Order Fulfillments to Order Items:
One fulfillment can contain many order items.

Products to Order Items:
One product can appear in many historical orders.

All order-related foreign keys must preserve
historical purchase information.

Avoid cascading deletion of historical orders
when a user or product is deleted.

## 11. Monetary Data Rules

- Use PostgreSQL NUMERIC for monetary columns.
- Use Python Decimal for financial calculations.
- Never trust frontend-supplied financial totals.
- Never use floating-point arithmetic for totals.
- Store purchase-time unit prices in order items.
- Calculate each item subtotal server-side.
- Calculate each fulfillment subtotal server-side.
- Calculate the parent order total server-side.

For the minimum Sprint 2 implementation:

Order total = sum of all fulfillment subtotals.

Shipping fees, taxes and discounts are not included
unless explicitly implemented and documented.

Original purchase totals remain unchanged
when individual fulfillments are cancelled.

Do not represent cancelled amounts as actual
refunds unless refund functionality exists.

Currency decision:

The existing product schema does not provide
a confirmed currency field.

USD is the accepted MVP currency target. Existing product amounts have
no stored currency label; verify their denomination before applying the
USD configuration to existing prices.

Do not assume LKR, USD or GBP based only on
the product price or demonstration interface.

Use one explicitly configured currency consistently.
Store the currency snapshot in the order.

Multi-currency conversion is outside Sprint 2 scope.

## 12. Order Creation Transaction

Order creation must use a single database transaction.

Required operations:

1. Authenticate the buyer.
2. Coordinate access to the buyer's cart.
3. Check the idempotency key.
4. Return an existing matching order if applicable.
5. Load current cart items.
6. Reject empty carts.
7. Lock relevant product rows.
8. Revalidate product availability.
9. Revalidate available stock quantities.
10. Calculate prices using database values.
11. Create the parent order.
12. Group cart items by seller.
13. Create seller fulfillments.
14. Create order item snapshots.
15. Deduct purchased stock.
16. Clear purchased cart items.
17. Commit the complete transaction.

If any operation fails:

- Roll back the transaction.
- Preserve existing inventory.
- Preserve cart contents.
- Do not leave partial orders.
- Return an appropriate error response.

Use a consistent locking protocol across
cart changes, checkout and inventory updates.

Proposed lock order for cart and checkout operations:

1. Buyer account row.
2. Relevant product rows in ascending ID order.
3. Relevant cart item rows.

All cart mutation endpoints must follow
the agreed protocol, including existing endpoints.

Coordinate changes between the cart and order modules.

Do not perform external network requests while
holding inventory transaction locks.

## 13. Inventory Management Rules

Available stock is stored in products.stock_quantity.

Stock is not reserved during cart creation.

Stock is deducted only when an order is
successfully created.

Concurrent orders must not oversell inventory.

Use PostgreSQL row locking and database
transactions where required.

Seller stock updates must follow compatible
locking and validation rules.

No operation may produce negative stock.

## 14. Fulfillment Status Rules

Proposed permitted statuses:

- PENDING
- CONFIRMED
- PROCESSING
- SHIPPED
- DELIVERED
- CANCELLED

Allowed transitions:

PENDING -> CONFIRMED
CONFIRMED -> PROCESSING
PROCESSING -> SHIPPED
SHIPPED -> DELIVERED

PENDING -> CANCELLED
CONFIRMED -> CANCELLED

Rules:

- Validate transitions server-side.
- Validate seller ownership.
- Lock the fulfillment during status changes.
- Reject unsupported transitions.
- Terminal fulfillments cannot be reopened.
- Update updated_at when status changes.

## 15. Cancellation and Stock Restoration

When a permitted cancellation occurs:

1. Authenticate and authorize the seller.
2. Lock the fulfillment record.
3. Verify that cancellation is permitted.
4. Load associated order items.
5. Lock affected product rows in ID order.
6. Restore purchased stock quantities.
7. Set status to CANCELLED.
8. Record cancelled_at.
9. Commit all changes atomically.

Repeated cancellation requests must not
restore inventory more than once.

The fulfillment status and cancelled_at
must remain consistent.

Do not implement automatic refunds or claim
that a real payment has been refunded.

## 16. Aggregate Order Status

Derive the parent order status using
all seller fulfillment statuses.

Evaluate rules in this order:

1. All cancelled:
   CANCELLED

2. All delivered:
   DELIVERED

3. All terminal, with both delivered and cancelled:
   PARTIALLY_CANCELLED

4. All pending:
   PENDING

5. All non-cancelled fulfillments are confirmed,
   with no cancelled fulfillments:
   CONFIRMED

6. All non-cancelled fulfillments are shipped
   or delivered:
   SHIPPED

7. Any other valid combination:
   PROCESSING

A valid order must contain at least one fulfillment.

The aggregate status is calculated from
actual fulfillment records.

Do not permit clients to update the
aggregate order status directly.

Synchronize these rules with API_CONTRACTS.md
before implementation.

## 17. Payment Data Rules

Proposed development-only payment method:

TEST_PAYMENT

Proposed payment statuses:

- NOT_PAID
- TEST_CONFIRMED

Default payment status:

NOT_PAID

TEST_CONFIRMED represents a simulated payment.

Do not store real card numbers, CVV values
or payment-provider secrets.

Do not represent simulated payments as
completed real financial transactions.

Live payment processing is deferred.

## 18. Database Indexes

Review existing indexes before adding new ones.

Proposed indexes based on expected queries:

- products.seller_id
- products.category
- cart_items.buyer_id
- orders(buyer_id, created_at)
- order_fulfillments(order_id, seller_id)
- order_fulfillments(seller_id, status)
- order_items.fulfillment_id
- order_items.product_id

Unique constraints automatically create
supporting indexes in PostgreSQL.

Avoid redundant indexes.

## 19. Migration Plan

Existing migration:

001_create_products_and_cart_items.sql

Next version-controlled migration:

002_add_product_availability.sql

Owner:
Member 01 - Seller and Product Management

Purpose:
Add `is_active BOOLEAN NOT NULL DEFAULT TRUE`. On a fresh database,
create the existing `users` table before applying 001 and 002 in order.
On a database already at 001, apply only 002. Verify the target before
each migration and apply it with `psql -v ON_ERROR_STOP=1 -1 -f` so a
failure rolls back the migration. Do not use ORM table creation as a
substitute for migrating existing tables.

Proposed subsequent migration:

003_create_orders_and_fulfillments.sql

Owner:
Member 04 - Order Management and Tracking

Purpose:
Create orders, order_fulfillments and
order_items tables.

Migration numbers must be verified against
the current integration branch.

Do not reuse an existing migration number.

Member 03 must request a coordinated migration
if additional cart constraints are required.

Migration requirements:

- Use explicit version-controlled SQL.
- Preserve all existing database records.
- Check existing data before adding constraints.
- Coordinate migration order.
- Test against an isolated PostgreSQL database.
- Do not silently rewrite existing migrations.
- Do not use DROP TABLE or TRUNCATE as a shortcut.
- Do not rely on create_all to alter existing tables.

## 20. Model Ownership

Member 01:

- backend/app/models/product.py
- Product availability migration

Member 02:

- No new database models expected.
- Consume the shared product model.

Member 03:

- backend/app/models/cart_item.py
- Cart validation and integrity behavior

Member 04:

Proposed new model files:

- backend/app/models/order.py
- backend/app/models/order_fulfillment.py
- backend/app/models/order_item.py
- Order-related migrations

Shared file:

backend/app/models/__init__.py

Model registration changes require integration
coordination.

## 21. Database Testing Requirements

Test at minimum:

- Valid product creation.
- Invalid product prices and stock.
- Unauthorized seller product modification.
- Duplicate cart item prevention.
- Invalid cart quantities.
- Inactive product purchase rejection.
- Successful order creation.
- Correct order price snapshots.
- Multi-seller fulfillment grouping.
- Correct stock deduction.
- Insufficient stock rejection.
- Concurrent checkout protection.
- Duplicate checkout prevention.
- Transaction rollback.
- Buyer order ownership.
- Seller fulfillment ownership.
- Invalid status transition rejection.
- Cancellation stock restoration.
- Duplicate cancellation protection.
- Historical order preservation.

Use isolated test data.

SQLite tests may support basic functionality,
but PostgreSQL concurrency and migration tests
must also be executed before claiming those
behaviors are verified.

## 22. Data Protection

- Never expose password hashes.
- Never expose database credentials.
- Restrict buyer delivery information to
  authorized users and relevant sellers.
- Do not expose one seller's order items
  to another seller.
- Do not use real customer information in tests.
- Do not include private data in screenshots.
- Avoid logging sensitive request contents.
- Preserve database integrity during migrations.

## 23. Definition of Done

Database implementation is complete when:

- Proposed models are implemented.
- Migrations are version-controlled.
- Existing data is preserved.
- Foreign keys and constraints are enforced.
- Order creation is transactional.
- Inventory cannot become negative.
- Duplicate orders are prevented.
- Ownership validation is implemented.
- Relevant PostgreSQL tests are executed.
- Actual schema matches documentation.

## 24. Document Status

This document defines a proposed Sprint 2
database implementation plan.

It is not evidence that the proposed tables
or migrations already exist.

Actual existing column types must be verified
against the source code.

The team must confirm the currency configuration,
payment method and aggregate status rules before
parallel implementation begins.

Follow AGENTS.md, BUSINESS_WORKFLOW.md and
API_CONTRACTS.md.

Keep all shared documentation synchronized.


## 25. Accepted Sprint 2 Database Decisions

Status: Accepted
Decision Date: 2026-12-09

This section aligns the database implementation
with the accepted architecture decisions.

### Currency Configuration

- Configured MVP currency: USD.
- Verify existing product price semantics.
- Do not silently reinterpret existing prices.
- Use PostgreSQL NUMERIC and Python Decimal.
- Preserve purchase-time prices and currency.

### Payment Configuration

Supported payment method:

TEST_PAYMENT

Supported payment statuses:

- NOT_PAID
- TEST_CONFIRMED

Default payment status: NOT_PAID.

All payment simulations must be clearly labelled.
Do not store actual card information.

### Product Availability

Extend the existing product model with:

is_active BOOLEAN NOT NULL DEFAULT TRUE

Preserve existing product records.

Member 01 owns the product availability migration.

### Order Architecture

Use the following tables:

- orders
- order_fulfillments
- order_items

Member 04 owns order models and migrations.

Preserve existing users, products and cart_items
tables and relationships.

### Migration Sequence

002_add_product_availability.sql
Owner: Member 01

003_create_orders_and_fulfillments.sql
Owner: Member 04

Verify migration numbers before implementation.
Do not modify existing historical migrations.

### Transaction and Locking Protocol

For cart mutations and checkout:

1. Lock the authenticated buyer account row.
2. Lock relevant product rows in ascending ID order.
3. Lock relevant cart item rows.

Coordinate compatible locking across modules.

Order creation must atomically create orders,
deduct stock and clear purchased cart items.

Failed transactions must preserve existing data.

### Inventory Rules

- Cart operations do not reserve stock.
- Successful orders deduct stock.
- Valid cancellations restore stock exactly once.
- Negative inventory is prohibited.
- Duplicate orders must be prevented.

### Aggregate Order Status

Evaluate fulfillment statuses in this order:

1. All cancelled: CANCELLED
2. All delivered: DELIVERED
3. All terminal with delivered and cancelled:
   PARTIALLY_CANCELLED
4. All pending: PENDING
5. All confirmed: CONFIRMED
6. All non-cancelled shipped or delivered: SHIPPED
7. Any other valid combination: PROCESSING

An order must contain at least one fulfillment.

### Database Safety

- Use isolated databases for development tests.
- Preserve existing database records.
- Never reset shared or production databases.
- Verify PostgreSQL migrations and concurrency.
- Never commit database credentials.
- Report actual test results and limitations.

### Decision Authority

Follow the accepted decisions in docs/DECISIONS.md
and the synchronized docs/API_CONTRACTS.md.

Report unresolved conflicts before implementing
affected functionality.

These accepted decisions define the target schema
and do not indicate completed database migrations.
