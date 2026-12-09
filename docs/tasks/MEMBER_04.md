# DryLeaf Sprint 2 - Member 04

## 1. Assignment

Module:
Order Management and Tracking

Responsibility:
Full-stack feature development

Assigned branch:
feature/sprint2-orders

Integration branch:
develop/sprint-2

## 2. Required Context

Read AGENTS.md first.

Read relevant sections of:

- docs/PROJECT_CONTEXT.md
- docs/BUSINESS_WORKFLOW.md
- docs/API_CONTRACTS.md
- docs/DATABASE_SCHEMA.md
- docs/SPRINT_2_PLAN.md
- docs/DECISIONS.md

Use accepted architecture decisions.

Inspect actual source code before implementation.

Avoid repeatedly loading unrelated documentation
and source directories.

## 3. Objective

Implement a functional order management system
using the existing FastAPI backend, React
frontend and PostgreSQL database.

The module must support:

- Transactional order creation.
- Multi-vendor order fulfillment.
- Purchase-time price snapshots.
- Correct inventory deduction.
- Duplicate order prevention.
- Buyer order history.
- Seller order management.
- Fulfillment status updates.
- Buyer order tracking.
- Safe cancellation and stock restoration.

Member 03 owns the checkout frontend.

Member 04 owns the order creation backend
and order management interfaces.

## 4. Existing Implementation

The reviewed baseline contains:

- Buyer and seller authentication.
- JWT authentication.
- Role-based authorization.
- User database model.
- Product database model.
- CartItem database model.
- Cart creation and retrieval APIs.
- Seller dashboard.
- Product inventory information.

A complete order management implementation
was not identified in the reviewed baseline.

Preserve and reuse existing functionality.

Do not create duplicate authentication,
product or shopping cart models.

## 5. Backend Tasks

### Task 01 - Inspect Existing Architecture

Review:

- backend/app/models/user.py
- backend/app/models/product.py
- backend/app/models/cart_item.py
- backend/app/models/__init__.py
- backend/app/routers/buyer.py
- backend/app/routers/seller.py
- backend/app/core/dependencies.py
- backend/app/db/database.py
- Existing backend migrations and tests.

Verify:

- Primary key types.
- Foreign key relationships.
- Database session handling.
- Authentication requirements.
- Cart response structure.
- Product price precision.
- Existing stock validation.
- Transaction behavior.

Report conflicting contracts before editing.

### Task 02 - Order Database Models

Create the proposed models according to
docs/DATABASE_SCHEMA.md.

Suggested files:

backend/app/models/order.py
backend/app/models/order_fulfillment.py
backend/app/models/order_item.py

Required tables:

- orders
- order_fulfillments
- order_items

Use existing SQLAlchemy conventions.

Preserve existing user and product ID types.

Implement required:

- Primary keys.
- Foreign keys.
- Unique constraints.
- Monetary precision.
- Positive quantity constraints.
- Valid status constraints.
- Timestamp fields.
- Historical purchase snapshots.

Do not create duplicate product or user tables.

### Task 03 - Database Migration

Proposed migration:

backend/migrations/
003_create_orders_and_fulfillments.sql

Verify migration numbering before implementation.

Requirements:

- Create order-related tables.
- Add required constraints.
- Add necessary indexes.
- Preserve existing records.
- Preserve existing migrations.
- Avoid destructive database operations.
- Test against isolated PostgreSQL.

Coordinate model registration changes with
the integration lead.

Do not rely on create_all as a replacement
for database migrations.

### Task 04 - Order Request and Response Schemas

Suggested schema location:

backend/app/schemas/order.py

Implement schemas for:

- Delivery information.
- Order creation request.
- Order item response.
- Seller fulfillment response.
- Buyer order response.
- Paginated order history.
- Fulfillment status update request.

Follow docs/API_CONTRACTS.md.

Validate required fields and field lengths.

Use Decimal for monetary values.

Never expose password hashes, credentials
or unrelated private information.

### Task 05 - Order Creation API

Implement:

POST /buyer/orders

Role:
Authenticated buyer

Required header:

Idempotency-Key: UNIQUE_CHECKOUT_IDENTIFIER

Example request:

{
  "delivery": {
    "recipient_name": "Example Buyer",
    "phone": "0771234567",
    "address_line_1": "Example Address",
    "address_line_2": null,
    "city": "Matara",
    "postal_code": "81000",
    "country": "Sri Lanka"
  },
  "payment_method": "TEST_PAYMENT"
}

Use the accepted payment configuration.

Requirements:

- Authenticate the buyer.
- Validate checkout information.
- Reject empty carts.
- Retrieve the buyer's actual cart.
- Validate product existence.
- Validate product availability.
- Revalidate stock quantities.
- Calculate actual prices server-side.
- Create a persistent parent order.
- Group order items by seller.
- Create seller fulfillments.
- Store purchase-time item snapshots.
- Deduct purchased stock.
- Clear successfully purchased cart items.
- Return the actual created order.

Do not trust frontend-provided prices,
totals, stock or ownership identifiers.

### Task 06 - Transactional Order Processing

Order creation must be atomic.

Perform all related database changes
within one coordinated transaction.

Required sequence:

1. Lock or coordinate the buyer account.
2. Check the idempotency key.
3. Load the buyer's cart.
4. Reject empty carts.
5. Lock product rows in ascending ID order.
6. Lock relevant cart item rows.
7. Validate product availability and stock.
8. Calculate authoritative order totals.
9. Create parent order.
10. Create seller-specific fulfillments.
11. Create order item snapshots.
12. Deduct purchased quantities.
13. Clear purchased cart items.
14. Commit the transaction.

Coordinate the locking protocol with
Members 01 and 03.

All related cart mutation endpoints must
follow a compatible locking protocol.

If any operation fails:

- Roll back all order changes.
- Preserve original inventory.
- Preserve shopping cart contents.
- Do not leave partial fulfillments.
- Return an appropriate API error.

Do not perform external network requests
inside the database transaction.

### Task 07 - Duplicate Order Prevention

Implement idempotent checkout processing.

Requirements:

- Scope idempotency keys to the buyer.
- Enforce database uniqueness.
- Store a normalized checkout request hash.
- Return the existing matching order
  when the same request is retried.
- Reject conflicting reuse of a key.
- Prevent duplicate stock deductions.
- Prevent duplicate order creation.

Check existing idempotency records before
rejecting an empty cart on a retry.

Handle concurrent duplicate requests safely.

Coordinate retry behavior with Member 03.

### Task 08 - Multi-Vendor Fulfillment

One buyer checkout creates one parent order.

Group purchased products by seller.

Each participating seller receives one
seller-specific fulfillment.

Requirements:

- Each fulfillment references its parent order.
- Each fulfillment belongs to one seller.
- Each order item belongs to the correct seller.
- Calculate seller subtotals independently.
- Calculate the complete order total.
- Preserve original purchase prices.
- Restrict sellers to their own fulfillments.

Do not expose another seller's order items
through seller-facing APIs.

### Task 09 - Buyer Order History API

Implement:

GET /buyer/orders

Role:
Authenticated buyer

Requirements:

- Return only the buyer's own orders.
- Include order identifiers.
- Include creation timestamps.
- Include original purchase totals.
- Include payment status.
- Include derived order status.
- Support pagination.
- Use deterministic ordering.
- Handle empty order history.

Follow the agreed API response structure.

### Task 10 - Buyer Order Details API

Implement:

GET /buyer/orders/{order_id}

Role:
Authenticated buyer

Return:

- Order ID.
- Order creation timestamp.
- Original purchase total.
- Currency.
- Payment status.
- Overall order status.
- Delivery information.
- Seller fulfillments.
- Purchased product snapshots.

Requirements:

- Enforce buyer ownership.
- Reject inaccessible orders.
- Preserve historical product names and prices.
- Do not return unrelated buyer information.

### Task 11 - Seller Orders API

Implement:

GET /seller/orders

Role:
Authenticated seller

Requirements:

- Return only fulfillments owned by the seller.
- Include the parent order identifier.
- Include fulfillment identifier.
- Include relevant purchased products.
- Include seller subtotal.
- Include fulfillment status.
- Include creation timestamp.
- Support appropriate filtering and pagination.
- Handle empty results.

Seller identity must come from authentication.

Never accept a client-provided seller ID
as the authorization source.

### Task 12 - Seller Order Details API

Implement:

GET /seller/orders/{fulfillment_id}

Role:
Authenticated seller

Return:

- Fulfillment ID.
- Parent order ID.
- Seller-owned order items.
- Relevant delivery information.
- Seller subtotal.
- Fulfillment status.
- Creation timestamp.

Do not expose other sellers' products,
subtotals or private fulfillment data.

### Task 13 - Fulfillment Status Update API

Implement:

PATCH /seller/orders/{fulfillment_id}/status

Example request:

{
  "status": "CONFIRMED"
}

Supported statuses:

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

Requirements:

- Enforce seller authentication.
- Enforce fulfillment ownership.
- Validate status transitions.
- Lock fulfillment records as required.
- Update status timestamps.
- Reject invalid transitions.
- Prevent terminal statuses from reopening.

Return HTTP 409 for invalid transitions.

### Task 14 - Aggregate Order Status

Derive the parent order status from
actual seller fulfillment statuses.

Follow the accepted rules in DECISIONS.md.

Evaluate terminal conditions before
non-terminal status conditions.

Supported aggregate statuses include:

- PENDING
- CONFIRMED
- PROCESSING
- SHIPPED
- DELIVERED
- CANCELLED
- PARTIALLY_CANCELLED

Do not allow the frontend to directly
modify aggregate order status.

Avoid storing duplicate aggregate state
that can become inconsistent.

### Task 15 - Cancellation and Stock Restoration

Implement safe cancellation for permitted
fulfillment statuses.

Required sequence:

1. Authenticate and authorize the seller.
2. Lock the fulfillment.
3. Validate cancellation eligibility.
4. Load associated order items.
5. Lock affected products in ID order.
6. Restore purchased stock quantities.
7. Set fulfillment status to CANCELLED.
8. Record cancellation timestamp.
9. Commit the transaction.

Requirements:

- Restore stock exactly once.
- Prevent duplicate restoration.
- Preserve original purchase snapshots.
- Preserve original purchase totals.
- Reject invalid cancellations.
- Roll back failed operations.

Do not claim a financial refund has occurred.

Automatic payment refunds are outside
the Sprint 2 scope.

### Task 16 - Payment Status Handling

Use the accepted test payment configuration.

Supported proposed statuses:

- NOT_PAID
- TEST_CONFIRMED

TEST_CONFIRMED must represent an explicitly
simulated payment operation.

Never:

- Store actual card details.
- Trust client-generated payment success.
- Claim simulated payment as real payment.
- Implement unapproved payment gateways.

Keep payment status separate from
fulfillment status.

## 6. Frontend Tasks

Preserve the existing marketplace design.

Reuse existing layouts, API client,
authentication context and UI components.

### Task 17 - Order API Service

Suggested directory:

frontend/src/features/orders/

Suggested file:

frontend/src/features/orders/api.js

Implement operations for:

- Retrieve buyer orders.
- Retrieve buyer order details.
- Retrieve seller fulfillments.
- Retrieve seller fulfillment details.
- Update fulfillment status.

Coordinate order creation request handling
with Member 03.

Use the existing authenticated API client.

Handle loading, authorization, validation
and backend connection failures.

### Task 18 - Buyer My Orders Page

Proposed file:

frontend/src/pages/buyer/OrdersPage.jsx

Proposed route:

/buyer/orders

Display:

- Order ID.
- Order date.
- Purchased product summary.
- Original order total.
- Payment status.
- Overall order status.
- View Details action.

Requirements:

- Display actual database-backed orders.
- Handle empty order history.
- Handle loading and error states.
- Support pagination where appropriate.
- Preserve responsive design.

### Task 19 - Buyer Order Details Page

Proposed file:

frontend/src/pages/buyer/OrderDetailsPage.jsx

Proposed route:

/buyer/orders/{order_id}

Display:

- Actual order identifier.
- Purchase date.
- Purchased product snapshots.
- Quantities.
- Original prices.
- Order total.
- Delivery information.
- Payment status.
- Seller-specific fulfillment statuses.

Do not calculate historical totals using
current product prices.

Handle unauthorized or missing orders.

### Task 20 - Order Confirmation

Coordinate with Member 03.

After a successful order creation response:

- Display the actual order identifier.
- Display confirmed order information.
- Display the original purchase total.
- Display the actual payment status.
- Provide a link to order details.
- Provide a link to continue shopping.

Reuse the buyer order details page as the
confirmation destination where practical.

Do not display a fabricated order success.

### Task 21 - Seller Orders Page

Proposed file:

frontend/src/pages/seller/SellerOrdersPage.jsx

Proposed route:

/seller/orders

Display:

- Parent order identifier.
- Fulfillment identifier.
- Order date.
- Seller-owned product summary.
- Seller subtotal.
- Current fulfillment status.
- View Details action.

Requirements:

- Retrieve actual seller fulfillments.
- Handle loading states.
- Handle empty results.
- Handle backend errors.
- Preserve responsive design.

Never display another seller's fulfillment.

### Task 22 - Seller Order Details Page

Proposed file:

frontend/src/pages/seller/
SellerOrderDetailsPage.jsx

Proposed route:

/seller/orders/{fulfillment_id}

Display:

- Order information.
- Owned purchased products.
- Quantities.
- Purchase-time prices.
- Seller subtotal.
- Relevant delivery information.
- Fulfillment status.
- Permitted status update controls.

Only display actions allowed by the
current fulfillment status.

The backend remains responsible for
validating every status transition.

### Task 23 - Buyer Order Tracking Interface

Display actual fulfillment progress.

Example progress:

PENDING
-> CONFIRMED
-> PROCESSING
-> SHIPPED
-> DELIVERED

Handle cancelled fulfillments separately.

Requirements:

- Use status returned by the backend.
- Display individual seller fulfillment states.
- Display aggregate order status.
- Support refreshing the actual status.
- Do not fabricate tracking timestamps.
- Do not invent courier tracking numbers.

Manual status updates must be clearly
distinguished from live courier tracking.

### Task 24 - Seller Status Update Controls

Connect status update actions to:

PATCH /seller/orders/{fulfillment_id}/status

Requirements:

- Display permitted next statuses.
- Prevent duplicate pending submissions.
- Confirm cancellation where appropriate.
- Display successful updates.
- Refresh actual fulfillment data.
- Handle invalid status transition errors.
- Handle unauthorized operations.

Do not update the displayed status as
successful before backend confirmation.

### Task 25 - Navigation Integration

Coordinate new order routes with
the integration lead.

Buyer routes:

- /buyer/orders
- /buyer/orders/{order_id}

Seller routes:

- /seller/orders
- /seller/orders/{fulfillment_id}

Preserve existing buyer and seller dashboards.

Coordinate changes to:

- frontend/src/app/App.jsx
- frontend/src/layouts/BuyerLayout.jsx
- frontend/src/layouts/SellerLayout.jsx
- Shared navigation components.

Do not overwrite other members' routes.

## 7. File Ownership

Proposed primary backend files:

- backend/app/models/order.py
- backend/app/models/order_fulfillment.py
- backend/app/models/order_item.py
- backend/app/schemas/order.py
- backend/app/routers/orders.py
- Assigned order database migration
- Order-related backend tests

Proposed primary frontend files:

- frontend/src/features/orders/
- frontend/src/pages/buyer/OrdersPage.jsx
- frontend/src/pages/buyer/OrderDetailsPage.jsx
- frontend/src/pages/seller/SellerOrdersPage.jsx
- frontend/src/pages/seller/
  SellerOrderDetailsPage.jsx

Follow existing repository conventions.

Do not create unnecessary duplicate services.

## 8. Shared Files

Coordinate before editing:

- backend/app/main.py
- backend/app/models/__init__.py
- backend/app/models/product.py
- backend/app/models/cart_item.py
- backend/app/routers/buyer.py
- backend/app/routers/seller.py
- frontend/src/app/App.jsx
- BuyerLayout.jsx
- SellerLayout.jsx
- Shared API client.
- Shared CSS files.
- Database configuration.

Register order routers using the existing
FastAPI application structure.

Do not duplicate existing routes.

## 9. Integration Dependencies

### Member 01 - Seller Management

Coordinate:

- Product inventory updates.
- Product availability.
- Stock locking.
- Historical product preservation.
- Product schema changes.

### Member 02 - Buyer Marketplace

Coordinate:

- Updated product stock display.
- Product availability after orders.
- Product information refresh.

Do not implement catalogue functionality.

### Member 03 - Cart and Checkout

Coordinate:

- Checkout request schema.
- Delivery information validation.
- Payment method.
- Idempotency key handling.
- Order response schema.
- Cart locking protocol.
- Cart clearing after order success.
- Order details navigation.

Use one shared order creation endpoint.

Do not duplicate checkout interfaces.

## 10. Backend Testing

Use existing Pytest infrastructure.

Test:

- Successful order creation.
- Empty cart rejection.
- Invalid delivery information.
- Missing product handling.
- Inactive product rejection.
- Insufficient stock rejection.
- Correct price calculations.
- Correct price snapshots.
- Multi-vendor fulfillment grouping.
- Correct inventory deduction.
- Successful cart clearing.
- Failed checkout preserving cart contents.
- Complete transaction rollback.
- Duplicate order prevention.
- Conflicting idempotency key rejection.
- Concurrent checkout protection.
- Buyer order ownership.
- Seller fulfillment ownership.
- Unauthorized requests.
- Valid status transitions.
- Invalid status transition rejection.
- Cancellation stock restoration.
- Duplicate cancellation prevention.
- Historical order preservation.

Use isolated PostgreSQL databases for
concurrency and transaction tests.

SQLite tests alone are insufficient for
PostgreSQL row-locking verification.

Never modify production records.

## 11. Frontend Testing

Use existing Vitest and Playwright tooling.

Test:

- Buyer order history rendering.
- Empty order history.
- Buyer order details.
- Seller order list.
- Seller order details.
- Actual purchase-time prices.
- Fulfillment status display.
- Permitted status controls.
- Successful status updates.
- Invalid transition errors.
- Cancellation confirmation.
- Loading states.
- Backend errors.
- Unauthorized access.
- Responsive layouts.
- Checkout success navigation.

Use actual backend APIs for final
integrated workflow verification.

## 12. Implementation Priority

P0 - Mandatory:

- Inspect existing architecture.
- Create order models and migration.
- Implement order creation API.
- Implement transactional stock deduction.
- Implement duplicate order protection.
- Enforce buyer and seller ownership.
- Implement basic multi-vendor grouping.
- Implement buyer order history.
- Implement seller order retrieval.
- Integrate checkout with Member 03.
- Execute relevant tests.

P1 - Important:

- Detailed order interfaces.
- Fulfillment status update controls.
- Buyer tracking interface.
- Aggregate order status display.
- Safe cancellation and stock restoration.
- Additional integration tests.
- Responsive UI improvements.

If cancellation cannot be implemented safely,
do not enable cancellation functionality.

Security and transaction integrity are
mandatory for all implemented features.

Document incomplete functionality.

## 13. Acceptance Criteria

The module is accepted when:

1. A buyer submits a valid checkout.
2. The backend creates a persistent order.
3. Purchased items retain original prices.
4. Product stock is deducted correctly.
5. The purchased cart is cleared.
6. Multi-seller items are grouped correctly.
7. Duplicate submissions do not create
   duplicate orders or stock deductions.
8. Failed transactions preserve inventory.
9. Buyer can retrieve their own orders.
10. Seller can retrieve their own fulfillments.
11. Unauthorized order access is rejected.
12. Seller can update permitted statuses.
13. Buyer can view actual updated statuses.
14. Valid cancellation restores stock once.
15. Existing marketplace functionality
    remains operational.
16. Relevant automated tests are executed.

Any incomplete criteria must be documented.

## 14. Out of Scope

Do not implement:

- Seller product management forms.
- Buyer catalogue redesign.
- Duplicate shopping cart APIs.
- Duplicate checkout interfaces.
- Live payment gateway.
- Automatic financial refunds.
- External courier integrations.
- AI forecasting engine.
- Administrator dashboard.
- Authentication redesign.

## 15. Suggested Commit Milestones

Use actual completed work to determine commits.

Examples:

feat(orders): add order database models

feat(db): add order and fulfillment migration

feat(orders): implement transactional checkout

feat(orders): add idempotent order creation

feat(orders): implement seller fulfillment grouping

feat(orders): add buyer order history API

feat(orders): add seller order management API

feat(orders): implement fulfillment status updates

feat(orders-ui): add buyer order history page

feat(orders-ui): add seller order management page

feat(tracking): display fulfillment progress

test(orders): verify transaction rollback

test(orders): verify ownership and concurrency

docs(orders): document integration requirements

Do not fabricate commits or contributions.

Use the actual contributor's Git identity.

## 16. Pull Request Requirements

Target branch:

develop/sprint-2

Include:

- Implemented feature summary.
- Changed files.
- Database models and migrations.
- API changes.
- Transaction handling explanation.
- Frontend screenshots.
- Actual backend test results.
- Actual frontend test results.
- PostgreSQL verification results.
- Integration requirements.
- Known limitations.

Request review from another team member.

Do not merge directly into main.

## 17. Agent Execution Rules

Before coding:

- Verify the assigned Git branch.
- Read relevant project instructions.
- Inspect existing models and APIs.
- Confirm accepted architecture decisions.
- Identify transaction and migration dependencies.
- Provide a concise implementation plan.

During implementation:

- Work within the assigned module.
- Preserve existing functionality.
- Reuse existing architecture.
- Follow shared API contracts.
- Protect database integrity.
- Coordinate changes with other members.
- Avoid unnecessary dependencies.
- Keep context usage efficient.

After implementation:

- Review git diff.
- Execute relevant automated tests.
- Verify PostgreSQL transaction behavior.
- Document remaining limitations.
- Suggest meaningful commits.
- Obtain member approval before push or merge.

## 18. Required Final Report

Report:

- Completed tasks.
- Incomplete tasks.
- Changed files.
- Database models.
- Database migrations.
- API endpoints implemented.
- Transaction handling.
- Inventory consistency verification.
- Actual backend test results.
- Actual frontend test results.
- PostgreSQL verification results.
- Integration requirements.
- Known limitations.
- Suggested commit messages.

Never claim functionality is complete
without supporting implementation evidence.
