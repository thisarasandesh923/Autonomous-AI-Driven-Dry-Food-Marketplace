# DryLeaf - Sprint 2 Architecture Decisions

## 1. Purpose

This document records proposed shared architecture
decisions for Sprint 2.

The team must approve these decisions before
parallel feature implementation.

Once approved, this document takes precedence
over conflicting proposed decisions in older
Sprint 2 planning documents.

Existing source code remains the reference
for the current implementation baseline.

## 2. Currency

Decision: USD for the Sprint 2 MVP.

Reason:
Maintain consistency with the existing
international marketplace design.

Implementation:

- Use one configured marketplace currency.
- Use Decimal for monetary calculations.
- Preserve existing product price values.
- Store the currency in order snapshots.
- Do not perform automatic currency conversion.
- Verify existing price semantics before
  adopting this configuration.

Multi-currency support is deferred.

## 3. Payment

Decision: TEST_PAYMENT.

Payment statuses:

- NOT_PAID
- TEST_CONFIRMED

Rules:

- TEST_PAYMENT is a simulated payment method.
- Clearly label it as a test payment.
- Never collect real card details.
- Never claim a real financial transaction.
- Default payment status is NOT_PAID.
- TEST_CONFIRMED may only represent a
  successfully completed simulation.

Live payment gateway integration is deferred.

## 4. Product Data Model

Decision:
Preserve the existing product model.

Canonical fields include:

- id
- seller_id
- name
- description
- category
- pack_size
- price
- stock_quantity
- image_url

Proposed additional field:

- is_active

Verify actual existing schema definitions.

Do not introduce product variants or duplicate
product models during Sprint 2.

Adapt the frontend to the canonical backend
product response structure.

## 5. Authentication

Decision:
Preserve existing JWT authentication.

- Preserve buyer and seller roles.
- Enforce authorization on the backend.
- Enforce resource ownership.
- Do not redesign authentication.
- Do not introduce hardcoded accounts.

Two-factor authentication is deferred.

## 6. Marketplace Access

Decision:
Preserve authenticated buyer-only access
to the existing catalogue APIs.

The frontend must handle authentication
requirements consistently.

Do not introduce public API access without
team approval.

## 7. Marketplace Order Architecture

Decision:
Use a multi-vendor parent order architecture.

One buyer checkout creates:

- One parent order.
- One fulfillment per participating seller.
- Associated order items.

Sellers may access only their own fulfillments.

Buyers may access only their own orders.

## 8. Checkout Endpoint

Decision:
Use a single order creation endpoint.

POST /buyer/orders

Member 03 owns the checkout frontend.

Member 04 owns the order creation backend.

Do not introduce duplicate checkout endpoints.

Require an idempotency key to prevent
unintended duplicate orders.

## 9. Inventory

Decision:
Deduct inventory during successful order creation.

- Cart operations do not reserve stock.
- Checkout must revalidate stock.
- Order creation must be transactional.
- Prevent negative inventory.
- Prevent concurrent overselling.
- Failed orders must preserve inventory and cart.

Permitted cancellations must restore
inventory exactly once.

## 10. Fulfillment Statuses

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

All other transitions must be rejected.

## 11. Aggregate Order Status

Use the following rules in the specified order:

1. All fulfillments cancelled:
   CANCELLED

2. All fulfillments delivered:
   DELIVERED

3. All fulfillments terminal, containing
   delivered and cancelled fulfillments:
   PARTIALLY_CANCELLED

4. All fulfillments pending:
   PENDING

5. All fulfillments confirmed:
   CONFIRMED

6. All non-cancelled fulfillments are
   shipped or delivered:
   SHIPPED

7. Any other valid combination:
   PROCESSING

The parent order status must be derived
from fulfillment records.

Do not allow direct client updates to
the aggregate order status.

## 12. Delivery

Decision:
Use manual fulfillment status updates.

- Collect required delivery information.
- Allow authorized sellers to update status.
- Allow buyers to view actual order status.
- Do not fabricate courier tracking numbers.
- Do not claim external courier integration.

Automated delivery integration is deferred.

## 13. Frontend Integration

Decision:
Use actual backend APIs for the final MVP.

VITE_DATA_MODE=api

- Preserve existing UI design.
- Preserve reusable components.
- Do not unnecessarily rewrite the frontend.
- Remove incompatible live data assumptions.
- Handle loading, empty and error states.
- Do not silently fall back to mock data.

Demo mode may remain available separately.

## 14. AI and Administrator Features

Decision:
Prioritize the core marketplace MVP.

Preserve existing AI demonstration components.

Do not fabricate AI predictions or live metrics.

The following features are deferred:

- Functional AI forecasting engine.
- Automated vendor verification.
- Quality compliance automation.
- Full administrator dashboard.
- Advanced recommendation engine.
- Customer review system.

## 15. Database Migrations

Proposed migration sequence:

002_add_product_availability.sql
Owner: Member 01

003_create_orders_and_fulfillments.sql
Owner: Member 04

Verify migration numbers before implementation.

- Preserve existing data.
- Do not modify historical migrations.
- Test against isolated PostgreSQL databases.
- Coordinate shared model registration.

## 16. Shared File Ownership

Member 01:

- Seller product APIs.
- Product model.
- Seller product management UI.

Member 02:

- Product catalogue APIs.
- Catalogue API adapter.
- Product catalogue and details UI.

Member 03:

- Cart APIs.
- Cart and checkout UI.
- Add to Cart integration.

Member 04:

- Order APIs.
- Order models and migrations.
- Buyer and seller order interfaces.

Integration lead:

- frontend/src/app/App.jsx
- backend/app/main.py
- backend/app/models/__init__.py
- Shared application navigation.
- Integration conflict resolution.

Coordinate changes to shared files.

## 17. Testing and Integration

- Use actual backend APIs.
- Use isolated test databases.
- Execute relevant automated tests.
- Verify PostgreSQL transaction behavior.
- Verify resource ownership.
- Verify the complete marketplace workflow.
- Document actual results and limitations.

Do not claim unexecuted tests passed.

## 18. Decision Status

Status: Accepted

Approval Date: 2026-12-09

Approved by: All four DryLeaf development team members.

The shared Sprint 2 architecture decisions
have been accepted by the development team.

All members must follow these decisions
during implementation.

Accepted decisions take precedence over
conflicting proposed planning decisions.

Any future architecture change requires
team agreement and documentation updates.
