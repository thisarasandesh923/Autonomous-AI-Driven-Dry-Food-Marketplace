# DryLeaf - Business Workflow

## 1. Purpose

This document defines the shared business workflow
for the DryLeaf Sprint 2 marketplace MVP.

It establishes the expected interaction between
buyers, sellers, products, carts and orders.

This document describes the target implementation,
not a claim that all features are already completed.

## 2. Business Objective

Develop a functional multi-vendor marketplace
for Sri Lankan dry food products.

The Sprint 2 implementation must prioritize
a complete and consistent marketplace workflow
before introducing advanced AI capabilities.

## 3. System Actors

### Buyer

A registered customer who can:

- Log into the marketplace.
- Browse available products.
- Search and filter products.
- View product details.
- Add products to a shopping cart.
- Manage cart quantities.
- Provide delivery information.
- Place orders.
- View order history.
- Track order status.

### Seller

A registered vendor who can:

- Log into the seller dashboard.
- Create product listings.
- Update owned products.
- Manage product availability.
- Manage available stock.
- Receive customer orders.
- View owned order items.
- Update permitted order statuses.
- Monitor inventory.

### Administrator

A future system actor responsible for:

- Seller verification.
- Product moderation.
- Quality compliance.
- Marketplace administration.
- Dispute management.

Full administrator functionality is outside
the minimum Sprint 2 scope.

## 4. Authentication Workflow

1. A user registers as a buyer or seller.
2. The backend validates registration details.
3. Passwords are securely hashed.
4. The user logs in with valid credentials.
5. The backend issues an authentication token.
6. The frontend redirects the user according
   to their authenticated role.
7. Protected API requests require authentication.
8. Unauthorized operations must be rejected.

Reuse the existing authentication implementation.

Do not redesign authentication unnecessarily.

Two-factor authentication remains a separate
feature unless explicitly included in the sprint.

## 5. Seller Product Management Workflow

1. Seller logs into the seller dashboard.
2. Seller opens product management.
3. Seller enters product information.
4. Backend validates product information.
5. Product is associated with the authenticated
   seller account.
6. Product is saved in the database.
7. Eligible products become available in the
   buyer marketplace.
8. Seller can update owned product information.
9. Seller can update available stock.
10. Seller can deactivate owned products.

### Product Business Rules

- Product ownership must be enforced.
- Sellers cannot modify another seller's products.
- Product prices must be positive.
- Stock quantities cannot be negative.
- Product information must be validated.
- Unavailable products cannot be purchased.
- Historical order information must be preserved.
- Avoid destructive deletion of products that
  are referenced by orders.

Any active-status field or other schema changes
must be coordinated through the database plan.

## 6. Buyer Product Discovery Workflow

1. Buyer logs into the marketplace.
2. Buyer opens the product catalogue.
3. Frontend retrieves actual product information
   from the backend.
4. Buyer searches or filters products.
5. Buyer opens a product details page.
6. Buyer reviews price and availability.
7. Buyer selects the required quantity.
8. Buyer proceeds to add the product to the cart.

### Catalogue Business Rules

- The catalogue must use actual backend data
  during integrated demonstrations.
- Frontend and backend API contracts must match.
- Prices must use a consistent representation.
- Product availability must reflect backend data.
- Loading, empty and error states must be handled.
- Demo data must remain explicitly separated.
- Do not silently substitute demo data when
  the real backend fails.

## 7. Shopping Cart Workflow

1. Buyer selects an available product.
2. Buyer specifies the required quantity.
3. Frontend sends the request to the cart API.
4. Backend verifies buyer authentication.
5. Backend verifies product existence.
6. Backend validates available stock.
7. Backend creates or updates the cart item.
8. Buyer opens the shopping cart.
9. Buyer can update quantities.
10. Buyer can remove unwanted items.
11. Backend calculates the cart total.
12. Buyer proceeds to checkout.

### Cart Business Rules

- Each buyer can access only their own cart.
- Cart quantities must be positive integers.
- Requested quantities cannot exceed stock.
- Product prices must come from the database.
- Client-provided totals must not be trusted.
- Cart totals must be calculated server-side.
- Adding products to a cart does not reserve
  or deduct stock.
- Stock must be revalidated during checkout.

Reuse and extend the existing cart backend.

## 8. Checkout Workflow

1. Buyer reviews cart contents.
2. Buyer provides required delivery information.
3. Buyer selects a supported payment method.
4. Backend validates checkout information.
5. Backend checks that the cart is not empty.
6. Backend revalidates product availability.
7. Backend revalidates stock quantities.
8. Backend recalculates the order total.
9. Buyer confirms the order.
10. Backend creates the order.
11. Frontend displays order confirmation.

### Checkout Business Rules

- Checkout requires an authenticated buyer.
- Empty carts cannot be checked out.
- Invalid delivery information must be rejected.
- Prices must be calculated on the server.
- Failed checkout must not reduce stock.
- Repeated submissions must not create
  unintended duplicate orders.
- Payment simulation must never be represented
  as a completed financial transaction.

Live payment gateway integration is outside
the minimum Sprint 2 scope.

Use a clearly identified manual or test payment
workflow for the MVP.

## 9. Multi-Vendor Order Workflow

DryLeaf supports products from multiple sellers.

For Sprint 2, the proposed order structure is:

- One buyer checkout creates a parent order.
- The parent order contains order items.
- Each order item references its product and seller.
- Each seller can access only their own items.
- Seller-specific fulfillment status is tracked
  independently.
- The overall buyer order status is derived
  from the seller fulfillment states.

The exact database structure and API response
must be agreed in the shared schema and API
contract documentation before implementation.

## 10. Order Creation Transaction

Order creation must be atomic.

The backend must perform the following actions
inside a coordinated database transaction:

1. Retrieve the authenticated buyer's cart.
2. Validate all products and quantities.
3. Lock relevant inventory records where needed.
4. Revalidate available stock.
5. Calculate authoritative prices and totals.
6. Create the order.
7. Create order items.
8. Preserve purchased product and price snapshots.
9. Deduct purchased quantities from stock.
10. Clear the successfully purchased cart items.
11. Commit the transaction.

If any operation fails:

- Roll back all related changes.
- Preserve the buyer's cart.
- Do not leave incomplete orders.
- Do not leave partially deducted inventory.
- Return an appropriate error response.

## 11. Seller Order Processing Workflow

1. Seller logs into the seller dashboard.
2. Seller opens the orders page.
3. Backend retrieves orders containing products
   belonging to the authenticated seller.
4. Seller reviews relevant order information.
5. Seller processes the assigned fulfillment.
6. Seller updates its permitted status.
7. Backend validates the status transition.
8. Buyer can view the updated order information.

### Proposed Fulfillment Statuses

- PENDING
- CONFIRMED
- PROCESSING
- SHIPPED
- DELIVERED
- CANCELLED

### Proposed Status Transitions

PENDING -> CONFIRMED
CONFIRMED -> PROCESSING
PROCESSING -> SHIPPED
SHIPPED -> DELIVERED

PENDING -> CANCELLED
CONFIRMED -> CANCELLED

### Order Processing Rules

- Status transitions must be validated.
- Sellers cannot manage another seller's items.
- Delivered orders cannot be arbitrarily reopened.
- Cancellation and stock restoration must be
  handled consistently and atomically.
- Cancelled stock must not be restored twice.
- Shipping and delivery statuses are manually
  updated in the Sprint 2 MVP.
- Manual statuses do not imply integration
  with an external delivery provider.

## 12. Buyer Order Tracking Workflow

1. Buyer logs into the marketplace.
2. Buyer opens the My Orders page.
3. Backend retrieves the buyer's own orders.
4. Buyer selects an order.
5. Buyer views purchased products.
6. Buyer views order totals.
7. Buyer views fulfillment status.
8. Buyer views available delivery information.

### Tracking Business Rules

- Buyers cannot access other buyers' orders.
- Buyers cannot modify seller fulfillment status.
- Order totals must preserve purchase-time prices.
- Order status must come from the backend.
- Do not generate fake tracking information.

## 13. Cross-Module Dependencies

Seller Product Management:

Produces product records and inventory information.

Buyer Marketplace:

Consumes seller product records and provides
product discovery and selection.

Shopping Cart:

Consumes product identifiers, quantities,
prices and availability.

Checkout:

Consumes validated cart contents and
delivery information.

Order Management:

Creates persistent orders and manages
inventory deduction and fulfillment.

Order Tracking:

Consumes actual order and fulfillment data.

All modules must use shared API contracts
and compatible database relationships.

## 14. Error Handling Requirements

The system must handle:

- Invalid authentication.
- Unauthorized resource access.
- Invalid product information.
- Product not found.
- Product unavailable.
- Insufficient stock.
- Invalid cart quantity.
- Empty shopping cart.
- Invalid checkout information.
- Duplicate checkout submission.
- Invalid order status transitions.
- Database transaction failures.
- Backend connection failures.

Errors must be meaningful and must not
expose internal credentials or stack traces.

## 15. Minimum Sprint 2 Acceptance Criteria

The sprint is successful when the team
can demonstrate the following workflow:

1. Register or log in as a seller.
2. Create a product through the seller interface.
3. Verify that the product exists in the database.
4. Log in as a buyer.
5. Find the product in the actual marketplace.
6. View the product details.
7. Add the product to the shopping cart.
8. Update the cart quantity.
9. Review the correct cart total.
10. Complete checkout.
11. Create a persistent database order.
12. Verify correct inventory deduction.
13. Log in as the relevant seller.
14. View the received order.
15. Update the fulfillment status.
16. Log in as the buyer.
17. View the updated order status.

The demonstration must use integrated frontend
and backend functionality with isolated test data.

Any incomplete acceptance criteria must be
recorded honestly.

## 16. Future Development Scope

The following features may be developed after
the core marketplace workflow is functional:

- Live payment gateway.
- Automated vendor verification.
- Product quality compliance.
- Full administrator dashboard.
- AI demand forecasting engine.
- AI product recommendations.
- Automated business intelligence.
- External delivery provider integration.
- Customer ratings and reviews.
- Advanced seller analytics.
- Two-factor authentication.

Future features must not disrupt the existing
working marketplace workflow.

## 17. Shared Development Rules

- Follow AGENTS.md.
- Preserve existing functionality.
- Avoid unnecessary architectural changes.
- Respect assigned module ownership.
- Follow shared API contracts.
- Coordinate database migrations.
- Maintain clear Git commit history.
- Validate backend authorization.
- Execute relevant automated tests.
- Document actual implementation progress.

## 18. Document Status

This document defines the proposed Sprint 2
business workflow.

Schema details, payment methods, status
representation and API contracts must be
finalized before parallel implementation.

Changes to shared business rules require
team agreement and documentation updates.
