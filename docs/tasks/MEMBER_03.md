# DryLeaf Sprint 2 - Member 03

## 1. Assignment

Module:
Shopping Cart and Checkout

Responsibility:
Full-stack feature development

Assigned branch:
feature/sprint2-cart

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

Inspect actual source code before making changes.

Avoid repeatedly loading unrelated documentation,
generated files or source directories.

## 3. Objective

Implement a functional shopping cart and checkout
workflow using the existing FastAPI backend,
React frontend and PostgreSQL database.

Buyers must be able to:

- Add actual products to their cart.
- View persistent cart contents.
- Update product quantities.
- Remove unwanted items.
- Review server-calculated totals.
- Enter delivery information.
- Submit a valid checkout request.

The order creation backend belongs to Member 04.

Do not create duplicate order creation logic.

## 4. Existing Implementation

The reviewed baseline contains:

- Buyer authentication.
- Buyer dashboard.
- Product database model.
- CartItem database model.
- Add cart item API.
- Retrieve shopping cart API.
- Stock quantity validation.
- Buyer-specific cart ownership.
- Cart subtotal and total calculations.

The existing product purchase interface does
not connect Add to Cart to the actual cart API.

Preserve and extend the existing implementation.

Do not introduce a duplicate shopping cart model.

## 5. Backend Tasks

### Task 01 - Inspect Existing Cart Implementation

Review:

- backend/app/models/cart_item.py
- backend/app/schemas/cart.py
- backend/app/routers/buyer.py
- backend/app/models/product.py
- backend/tests/test_cart.py

Verify:

- Existing database constraints.
- Cart item ownership.
- Product relationships.
- Quantity validation.
- Existing API response structures.
- Current transaction behavior.
- Stock availability checks.
- Decimal price calculations.

Report conflicting documentation before editing.

### Task 02 - Improve Add to Cart API

Existing endpoint:

POST /buyer/cart/items

Request:

{
  "product_id": 1,
  "quantity": 2
}

Requirements:

- Require authenticated buyer access.
- Validate product existence.
- Validate positive integer quantity.
- Validate product availability.
- Validate available stock.
- Enforce buyer-specific cart ownership.
- Preserve existing cart item behavior.
- Prevent duplicate cart rows.
- Return the updated cart item.

Adding an existing product must increase
the existing cart quantity.

The combined quantity must not exceed stock.

Return HTTP 409 for insufficient stock.

Coordinate is_active handling with Member 01.

### Task 03 - Retrieve Shopping Cart

Existing endpoint:

GET /buyer/cart

Requirements:

- Return only the authenticated buyer's cart.
- Retrieve actual product information.
- Return accurate product quantities.
- Calculate item subtotals.
- Calculate total cart quantity.
- Calculate total cart value.
- Handle empty carts.
- Identify unavailable products appropriately.

Preserve the existing response contract.

Use Python Decimal for financial calculations.

Do not trust frontend-supplied totals.

### Task 04 - Update Cart Item Quantity

Implement:

PATCH /buyer/cart/items/{cart_item_id}

Request:

{
  "quantity": 3
}

Requirements:

- Enforce buyer authentication.
- Enforce cart item ownership.
- Validate product availability.
- Require a positive integer quantity.
- Reject quantities exceeding available stock.
- Replace the existing quantity.
- Return the updated cart item.
- Preserve existing cart data when validation fails.

This operation replaces the quantity.

It must not behave as an additional quantity.

Return HTTP 404 for inaccessible cart items.

Return HTTP 409 for stock conflicts.

### Task 05 - Remove Cart Item

Implement:

DELETE /buyer/cart/items/{cart_item_id}

Requirements:

- Enforce buyer authentication.
- Enforce cart item ownership.
- Remove only the requested owned cart item.
- Preserve other cart items.
- Return HTTP 204 on success.

Removing a cart item must not change
product inventory quantities.

### Task 06 - Cart Transaction Safety

Coordinate with Member 04.

All cart mutations must use the shared
transaction and locking protocol.

Proposed locking order:

1. Authenticated buyer account row.
2. Relevant product rows in ascending ID order.
3. Relevant cart item rows.

Requirements:

- Prevent duplicate cart records.
- Prevent lost cart updates.
- Coordinate cart changes with checkout.
- Prevent unauthorized cart mutations.
- Do not reserve stock during cart operations.
- Do not deduct inventory during cart operations.

Order creation is responsible for actual
inventory deduction.

Verify PostgreSQL concurrency behavior.

### Task 07 - Cart Data Integrity

Preserve the existing CartItem model.

Ensure:

- Positive integer quantities.
- Valid buyer references.
- Valid product references.
- Unique buyer and product combinations.

Review existing constraints before adding
new constraints.

Any required database migration must be
coordinated with the integration lead.

Do not independently reuse migration numbers.

## 6. Frontend Tasks

### Task 08 - Cart API Service

Suggested directory:

frontend/src/features/cart/

Suggested file:

frontend/src/features/cart/api.js

Implement API operations for:

- Add cart item.
- Retrieve cart.
- Update cart quantity.
- Remove cart item.

Use the existing authenticated API client.

Requirements:

- Handle loading states.
- Handle authentication errors.
- Handle validation errors.
- Handle stock conflicts.
- Handle backend connection failures.

Do not create duplicate authentication logic.

### Task 09 - Add to Cart Integration

Coordinate with Member 02.

Existing component:

frontend/src/features/catalogue/components/
ProductPurchasePanel.jsx

Implement the Add to Cart action using:

POST /buyer/cart/items

Required input:

- Product ID.
- Selected quantity.

Requirements:

- Use the canonical product identifier.
- Disable action when product is unavailable.
- Prevent repeated submissions while pending.
- Display successful cart addition feedback.
- Display actual backend errors.
- Update cart state after successful addition.

The backend remains the authoritative
source for stock validation.

Member 02 owns product display and
quantity selection.

Member 03 owns actual cart operations.

Agree on the component interface before
editing shared catalogue components.

### Task 10 - Cart State Management

Use a simple shared cart state solution
consistent with the existing architecture.

Requirements:

- Load actual cart contents from the API.
- Refresh after successful mutations.
- Keep cart quantities consistent.
- Keep cart totals synchronized.
- Clear user-specific cached state on logout.
- Prevent data leakage between buyer accounts.

Do not use localStorage as the authoritative
shopping cart database.

Do not introduce an unnecessary global
state management dependency.

### Task 11 - Shopping Cart Page

Proposed file:

frontend/src/pages/buyer/CartPage.jsx

Proposed route:

/buyer/cart

Display:

- Product image or placeholder.
- Product name.
- Pack size.
- Unit price.
- Selected quantity.
- Item subtotal.
- Total cart quantity.
- Total cart price.
- Update quantity controls.
- Remove item action.
- Proceed to Checkout button.

Requirements:

- Use actual API responses.
- Handle loading states.
- Handle empty cart states.
- Handle unavailable products.
- Handle failed quantity updates.
- Handle failed removal operations.
- Preserve responsive design.

Disable checkout for empty carts.

Do not fabricate shipping fees, taxes,
discounts or additional charges.

### Task 12 - Cart Navigation

Provide an appropriate shopping cart
navigation entry for authenticated buyers.

Display the actual cart quantity where
supported by the existing layout.

Coordinate changes to:

- frontend/src/layouts/BuyerLayout.jsx
- frontend/src/app/App.jsx
- Shared navigation components.

Do not modify another member's routes
without coordination.

### Task 13 - Checkout Page

Proposed file:

frontend/src/pages/buyer/CheckoutPage.jsx

Proposed route:

/buyer/checkout

Display:

- Current cart items.
- Server-calculated order summary.
- Delivery information form.
- Supported test payment method.
- Confirm Order button.

Requirements:

- Require buyer authentication.
- Retrieve current cart information.
- Reject checkout for empty carts.
- Validate required delivery fields.
- Display meaningful validation messages.
- Disable repeated submissions.
- Handle order API errors.
- Preserve cart contents after failed checkout.

Use the existing design system.

### Task 14 - Delivery Information Form

Required fields:

- recipient_name
- phone
- address_line_1
- city
- postal_code
- country

Optional field:

- address_line_2

Requirements:

- Validate required values.
- Validate reasonable field lengths.
- Accept supported phone formats.
- Trim unnecessary whitespace.
- Display backend validation errors.
- Do not expose personal data in logs.

Do not implement unnecessary address
verification or external geocoding services.

The backend must perform its own validation.

### Task 15 - Test Payment Interface

Use the accepted payment decision.

Proposed method:

TEST_PAYMENT

Requirements:

- Clearly label the method as simulated.
- Never request real card details.
- Never claim that actual money was transferred.
- Never send a client-generated payment success status.
- Display payment status returned by the backend.

Live payment gateway integration is
outside the Sprint 2 scope.

### Task 16 - Order Creation API Integration

Coordinate with Member 04.

Shared endpoint:

POST /buyer/orders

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

Requirements:

- Generate a unique checkout identifier.
- Reuse the identifier when retrying the
  same logical checkout attempt.
- Do not generate a new identifier for every
  network retry.
- Use a new identifier when deliberately
  starting a different checkout request.
- Handle successful order creation.
- Handle insufficient stock conflicts.
- Handle unavailable product conflicts.
- Handle validation failures.
- Handle network errors.

Never send authoritative:

- Buyer ID.
- Seller ID.
- Product prices.
- Order totals.
- Inventory deductions.
- Payment success status.

Member 04 owns the order creation backend.

Do not create another checkout backend endpoint.

### Task 17 - Checkout Success Handling

After a confirmed successful API response:

- Refresh the actual shopping cart state.
- Display successful order creation feedback.
- Navigate to the agreed order confirmation
  or order details route.
- Use the actual returned order identifier.

Coordinate the destination route with Member 04.

Do not clear the cart before the backend
confirms successful order creation.

Do not display a fabricated order confirmation.

## 7. File Ownership

Primary backend files:

- backend/app/routers/buyer.py
- backend/app/schemas/cart.py
- backend/app/models/cart_item.py
- backend/tests/test_cart.py

Primary frontend directories:

- frontend/src/features/cart/
- Cart-specific frontend components.
- Checkout-specific frontend components.

Proposed new frontend files:

- frontend/src/pages/buyer/CartPage.jsx
- frontend/src/pages/buyer/CheckoutPage.jsx

Follow existing repository conventions.

Avoid unnecessary duplicate components.

## 8. Shared Files

Coordinate before editing:

- frontend/src/app/App.jsx
- frontend/src/layouts/BuyerLayout.jsx
- frontend/src/features/catalogue/components/
  ProductPurchasePanel.jsx
- frontend/src/api/client.js
- backend/app/models/product.py
- backend/app/main.py
- Shared CSS files.
- Shared navigation components.
- Database migration files.

Member 02 owns the catalogue presentation.

Member 04 owns order creation and tracking.

Do not overwrite another member's work.

## 9. Integration Dependencies

### Member 01 - Seller Management

Consume actual product data:

- Product ID.
- Product price.
- Available stock.
- Product availability.

Coordinate product availability changes.

Do not implement seller inventory management.

### Member 02 - Buyer Marketplace

Receive:

- Selected product ID.
- Selected quantity.

Provide an Add to Cart integration interface.

Coordinate ProductPurchasePanel changes.

Do not redesign the entire catalogue.

### Member 04 - Order Management

Submit checkout through:

POST /buyer/orders

Coordinate:

- Checkout request schema.
- Delivery information schema.
- Payment method.
- Idempotency key handling.
- Error response formats.
- Order confirmation response.
- Cart transaction locking.
- Checkout success navigation.

Do not duplicate order creation logic.

## 10. Backend Testing

Use existing Pytest infrastructure.

Test:

- Successful cart item creation.
- Existing cart quantity increment.
- Cart retrieval.
- Empty cart response.
- Correct item subtotal calculation.
- Correct cart total calculation.
- Successful quantity update.
- Successful cart item removal.
- Zero or negative quantity rejection.
- Insufficient stock rejection.
- Missing product rejection.
- Inactive product rejection after integration.
- Unauthorized requests.
- Seller attempting buyer-only cart operations.
- Cross-buyer cart access rejection.
- Duplicate cart item prevention.
- Concurrent cart updates.
- Inventory unchanged by cart operations.

Use isolated test data.

Use PostgreSQL tests for concurrency
and transaction verification.

Never modify production database records.

## 11. Frontend Testing

Use existing Vitest and Playwright tooling.

Test:

- Successful Add to Cart action.
- Cart page rendering.
- Empty cart display.
- Cart quantity update.
- Cart item removal.
- Correct price display.
- Backend error handling.
- Loading states.
- Checkout form validation.
- Test payment labels.
- Duplicate submission prevention.
- Checkout request construction.
- Idempotency key reuse on retry.
- Order success navigation.
- Failed checkout preserving cart state.
- Mobile responsive behavior.

Mocked API responses may be used in
isolated component tests.

The final integrated demonstration must
use actual backend APIs.

## 12. Implementation Priority

P0 - Mandatory:

- Inspect existing cart implementation.
- Preserve existing authentication.
- Integrate Add to Cart.
- Retrieve actual cart contents.
- Implement Shopping Cart page.
- Display server-calculated totals.
- Implement basic checkout form.
- Integrate the shared order creation API.
- Enforce cart ownership.
- Execute relevant tests.

P1 - Important:

- Quantity update operation.
- Cart item removal.
- Shared cart quantity indicator.
- Improved stock error handling.
- Responsive interface improvements.
- Additional integration tests.

Transaction safety and idempotency are
mandatory for implemented checkout behavior.

Do not skip data integrity requirements
to complete features faster.

Document incomplete functionality.

## 13. Acceptance Criteria

The module is accepted when:

1. A buyer logs into the existing system.
2. Buyer opens an actual product.
3. Buyer adds a valid quantity to the cart.
4. Cart item persists in the database.
5. Buyer opens the shopping cart.
6. Actual cart contents are displayed.
7. Server-calculated totals are correct.
8. Buyer can update cart quantities.
9. Buyer can remove cart items.
10. Invalid quantities are rejected.
11. Other buyers' cart items are inaccessible.
12. Buyer opens the checkout interface.
13. Required delivery fields are validated.
14. Test payment is clearly identified.
15. Checkout submits the agreed API request.
16. Successful checkout uses an actual order ID.
17. Failed checkout preserves the cart.
18. Existing authentication remains functional.
19. Relevant automated tests are executed.

Any order-related criteria requiring Member 04
must be verified after integration.

Do not claim incomplete criteria are achieved.

## 14. Out of Scope

Do not implement:

- Seller product management.
- Product catalogue redesign.
- Order database models.
- Order creation transactions.
- Inventory deduction.
- Cancellation stock restoration.
- Seller order management.
- Buyer order tracking.
- Real payment gateway integration.
- AI forecasting engine.
- Administrator dashboard.
- Authentication redesign.

## 15. Suggested Commit Milestones

Use actual completed work to determine commits.

Examples:

fix(cart): improve stock validation

feat(cart): implement quantity update API

feat(cart): implement cart item removal

feat(cart-ui): connect add to cart action

feat(cart-ui): implement shopping cart page

feat(checkout): add delivery information form

feat(checkout): integrate order creation API

test(cart): verify ownership and stock validation

test(checkout): verify submission and retry behavior

docs(cart): document integration requirements

Do not fabricate commits or contributions.

Use the actual contributor's Git identity.

## 16. Pull Request Requirements

Target branch:

develop/sprint-2

Include:

- Implemented feature summary.
- Changed files.
- API changes.
- Database changes, if applicable.
- Frontend screenshots.
- Actual backend test results.
- Actual frontend test results.
- Order module integration requirements.
- Known limitations.

Request review from another team member.

Do not merge directly into main.

## 17. Agent Execution Rules

Before coding:

- Verify the assigned Git branch.
- Read relevant project documentation.
- Inspect existing cart implementation.
- Confirm accepted architecture decisions.
- Identify shared component dependencies.
- Provide a concise implementation plan.

During implementation:

- Work only within the assigned scope.
- Preserve existing working functionality.
- Reuse existing API clients and components.
- Avoid unnecessary dependencies.
- Keep demo and live data separate.
- Coordinate changes with Members 02 and 04.
- Keep context usage efficient.

After implementation:

- Review git diff.
- Execute relevant automated tests.
- Verify actual API behavior.
- Document remaining limitations.
- Suggest meaningful commit messages.
- Obtain member approval before push or merge.

## 18. Required Final Report

Report:

- Completed tasks.
- Incomplete tasks.
- Changed files.
- Cart APIs implemented.
- Frontend functionality implemented.
- Checkout integration status.
- Actual backend test results.
- Actual frontend test results.
- Database changes.
- Remaining integration requirements.
- Known limitations.
- Suggested commit messages.

Never claim functionality is complete
without supporting implementation evidence.

## 19. Cart Branch Handoff

- **Member 01** uses migration 002 for `products.is_active`. Add and
  quantity replacement reject inactive or insufficient-stock products
  with HTTP 409. Cart reads include `product.is_active` and
  `product.stock_quantity` so buyers can remove unavailable lines or
  reduce quantities to current stock. Confirm the denomination of seeded
  or existing prices before enabling the accepted USD storefront.
- **Member 02** can render `AddToCart` with `productId` (canonical
  integer `Product.id`), `quantity`, and `available` (active and
  enough stock for the selected quantity). The component uses the
  authenticated cart service and refreshes shared state on success.
  Preserve this interface when merging the catalogue adapter and
  product selection UI. Demo products use the disabled purchase action.
- **Member 04** should acquire the buyer lock with
  `lock_cart_buyer(session, buyer_id)` inside the order transaction,
  check the idempotency key, then lock products by ascending ID and lock
  the cart rows. Checkout submits only normalized delivery and
  `TEST_PAYMENT` with the `Idempotency-Key` header. Return the
  documented `id`, `total_price`, and `payment_status` on successful
  creation or replay. On integration, route successful checkout to
  `/buyer/orders/{order_id}`. The branch currently displays an
  authenticated, in-memory confirmation using the returned order.
- **Integration lead** should reconcile buyer routes and navigation in
  `App.jsx`, `BuyerLayout.jsx` and `DashboardPage.jsx`, and retain
  the `DELETE` method and `Idempotency-Key` header in the CORS allowlists.
  Use `VITE_DATA_MODE=api` for the integrated flow.

Cart currently provides `PATCH /buyer/cart/items/{cart_item_id}` for
replacement and `DELETE /buyer/cart/items/{cart_item_id}` for removal.
Missing or inaccessible items return HTTP 404. Removal returns HTTP 204.
The existing schema and migrations cover cart integrity. Checkout retry
keys and confirmations are kept in memory for the signed-in app
instance and are cleared on reload or logout.

Set `DRYLEAF_CART_PG_BIN` to an installed PostgreSQL binaries directory
and run `python -m pytest tests/test_cart_postgres.py` from `backend`
to exercise locking and migrations in a temporary loopback cluster.
The cart mobile Playwright test uses isolated HTTP fixtures with
`VITE_DATA_MODE=api`.

### Checkout recovery after a reload

An unchanged retry uses the same key during the signed-in app instance.
Changing the normalized delivery or cart lines starts a new attempt.
After an ambiguous response followed by a reload, cart contents alone
cannot establish whether the original order committed. The order
contract defines replay through POST with the same key and request body,
and currently provides no buyer-scoped lookup by attempt key. Saving
only the key is insufficient to replay the original request, and
submitting again against the current cart could represent a different
purchase. The client keeps delivery data and retry state in memory.

During Member 04 integration, agree on an authenticated, buyer-scoped
way to resolve an attempt without creating another order. One option is
a read-only attempt lookup that returns the committed order ID or an
explicit unresolved state. With that contract, the client could keep
only the opaque attempt key under the signed-in buyer's session and
offer recovery after reloading. Verify buyer isolation, unresolved
attempts, and the case where the order commits and clears the cart before
the original response is lost.
