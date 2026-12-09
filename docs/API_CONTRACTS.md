# DryLeaf - Sprint 2 API Contracts

## 1. Purpose

This document defines the shared API agreements
for Sprint 2 frontend and backend development.

Existing endpoints must be preserved where possible.
Proposed endpoints are not completed implementations.

Review actual source code before making changes.
Coordinate any incompatible contract changes.

## 2. API Configuration

Development API Base URL:
http://127.0.0.1:8000

Frontend Environment Variable:
VITE_API_URL

Live Integration Mode:
VITE_DATA_MODE=api

Content-Type:
application/json

Protected Request Header:
Authorization: Bearer ACCESS_TOKEN

Do not hardcode credentials or production URLs.

## 3. Common Conventions

- Use JSON request and response bodies.
- Use snake_case for API field names.
- Preserve existing integer user and product IDs.
- Use ISO 8601 UTC timestamps.
- Use positive integer quantities.
- Use decimal monetary values with two decimal places.
- Use Decimal for server-side financial calculations.
- Do not use floating-point arithmetic for order totals.
- Represent new monetary response fields as decimal strings.
- Preserve existing response compatibility.
- Validate requests using Pydantic.
- Enforce authentication and ownership server-side.

Currency must be explicitly agreed before implementation.
Do not silently convert currencies or invent currency values.

## 4. Authentication APIs

Status: Existing implementation.

### Register

POST /auth/register

Request:

{
  "name": "Example User",
  "email": "user@example.com",
  "password": "ExamplePassword123!",
  "role": "buyer"
}

Allowed registration roles:

- buyer
- seller

Preserve existing registration validation.

### Login

POST /auth/login

Request:

{
  "email": "user@example.com",
  "password": "ExamplePassword123!"
}

Response:

{
  "access_token": "JWT_TOKEN",
  "token_type": "bearer",
  "user": {
    "id": 1,
    "name": "Example User",
    "email": "user@example.com",
    "role": "buyer"
  }
}

### Current User

GET /auth/me

Authentication required.

Preserve existing response structure.

Authentication changes are outside the individual
feature scope unless approved by the team.

## 5. Seller Product Management APIs

Responsible Module:
Seller and Product Management

### Create Product

POST /seller/products

Status: Existing endpoint.

Role: seller

Illustrative request:

{
  "name": "Dried Mango",
  "description": "Sri Lankan dried mango",
  "category": "Dried Fruits",
  "pack_size": "250g",
  "price": "12.50",
  "stock_quantity": 50,
  "origin": "Sri Lanka",
  "image_url": null
}

Response:

HTTP 201 Created

Return the created product using the existing
ProductRead schema.

Required fields: `name`, `description`, `category`, `pack_size`,
`price`, `stock_quantity`, and `origin`. Origin is trimmed, non-empty
text of at most 100 characters. Optional nullable fields: `image_url`,
`ingredients`, `allergens`, `packaging`, `shelf_life`, and
`storage_instructions`.

`ProductCreate` rejects extra fields, including `is_active`. The flat
`ProductRead` response adds `id`, `seller_id`, and boolean `is_active`,
and serializes the decimal `price` as a JSON string. New products are
active by default. Currency and variants are not part of this response.

The seller_id must come from the authenticated
seller account, not the request body.

### Get Seller Dashboard

GET /seller/dashboard

Status: Existing endpoint.

Role: seller

Preserve existing response fields, including:

- message
- user
- snapshot_at
- summary
- inventory
- unavailable

Do not fabricate revenue, order statistics,
approval status or AI forecasts.

### Get Seller Products

GET /seller/products

Status: Implemented. Requires a seller bearer JWT.

HTTP 200 returns all products owned by the authenticated seller, ordered
by descending product ID. Items use the flat `ProductRead` schema, including
`is_active`; both active and inactive products are returned. No filtering
or pagination is applied. Empty inventory:

{
  "items": [],
  "total": 0
}

### Update Product

PATCH /seller/products/{product_id}

Status: Implemented. Requires a seller bearer JWT and product ownership.

Example request:

{
  "price": "13.50",
  "origin": "Matale"
}

HTTP 200 returns the updated flat `ProductRead`. Editable fields are
`name`, `description`, `category`, `price`, `pack_size`, `image_url`,
`origin`, `ingredients`, `allergens`, `packaging`, `shelf_life`, and
`storage_instructions`. Supplied values use the same validation as
creation. Omitted fields are not changed. Null clears only
`image_url`, `ingredients`, `allergens`, `packaging`, `shelf_life`,
or `storage_instructions`.

Empty payloads and unlisted fields (including `id`, `seller_id`,
`stock_quantity`, and `is_active`) are rejected. The database update
writes only the supplied metadata columns, not a stock snapshot.

### Update Product Availability

PATCH /seller/products/{product_id}/availability

Status: Implemented. Requires a seller bearer JWT and product ownership.

Request:

{
  "is_active": false
}

HTTP 200 returns the updated flat `ProductRead`. `is_active` is required
and must be a JSON boolean; additional fields are rejected. Sending the
same state again is safe. The endpoint changes only the availability flag
and does not delete the product, alter price or stock, or remove references.

### Seller Product Errors and Integration

- **401:** Missing or invalid bearer authentication.
- **403:** Authenticated account is not a seller.
- **404:** PATCH target is missing or not owned by the authenticated seller;
  both return the same error.
- **422:** Invalid request payload or path parameter.

Stock adjustments are deferred until Members 03 and 04 agree on atomic
adjustments, duplicate request prevention, and compatibility with order
deductions and cancellation restoration. No inventory conflict response
is implemented for these endpoints.

Member 02 must coordinate buyer filtering for inactive products. Member 03
must coordinate cart presentation and checkout revalidation for inactive
products, price changes, and reduced stock. Preserve order references and
purchase-time snapshots with Member 04.

## 6. Buyer Catalogue APIs

Responsible Module:
Buyer Marketplace and Catalogue Integration

### List Products

GET /products

Status: Existing endpoint.

Role: buyer

Existing supported query parameters:

- page
- page_size
- search
- category
- seller_id
- min_price
- max_price
- in_stock
- sort

Example:

GET /products?page=1&page_size=20&search=mango

Supported existing sort values:

- newest
- price_asc
- price_desc
- name_asc
- name_desc

Response structure:

{
  "items": [],
  "total": 0,
  "page": 1,
  "page_size": 20
}

Products must follow the agreed ProductRead schema.

Today, omitting `in_stock` returns both positive- and zero-stock
products; `true` selects positive stock and `false` selects zero stock.
Stock level is not an activation flag. The response exposes `is_active`,
but the catalogue does not yet filter on it. Coordinate that change
for both catalogue endpoints with Member 02.

### Product Details

GET /products/{product_id}

Status: Existing endpoint.

Role: buyer

Return product details and public seller information.

Illustrative response:

{
  "id": 1,
  "name": "Dried Mango",
  "description": "Sri Lankan dried mango",
  "category": "Dried Fruits",
  "pack_size": "250g",
  "price": "12.50",
  "stock_quantity": 50,
  "origin": "Sri Lanka",
  "image_url": null,
  "ingredients": null,
  "allergens": null,
  "packaging": null,
  "shelf_life": null,
  "storage_instructions": null,
  "is_active": true,
  "seller_id": 2,
  "seller": {
    "id": 2,
    "name": "Example Seller"
  }
}

Verify all fields against existing Pydantic schemas.

## 7. Catalogue Integration Rules

The current frontend expects fields such as:

- variants
- price_minor
- currency
- destinations

The existing backend uses:

- pack_size
- price
- stock_quantity

For Sprint 2, prioritize the existing backend
product model as the canonical source.

Adapt frontend components and services to
consume the actual backend response.

Do not introduce a second product model
or product variants without team approval.

Do not fabricate missing:

- Currency information
- Product approval status
- Destination eligibility
- Shipping estimates
- Inventory records

Real API mode must not silently fall back
to demonstration data.

Existing buyer-only API authentication must be
preserved unless the team explicitly approves
public catalogue access.

## 8. Shopping Cart APIs

Responsible Module:
Shopping Cart and Checkout

### Add Cart Item

POST /buyer/cart/items

Status: Existing endpoint.

Role: buyer

Request:

{
  "product_id": 1,
  "quantity": 2
}

The quantity is added to the existing cart
quantity for that buyer and product.

Backend must validate:

- Product existence
- Product availability
- Requested quantity
- Available stock
- Buyer authentication

Return HTTP 409 when stock is insufficient.

### Retrieve Shopping Cart

GET /buyer/cart

Status: Existing endpoint.

Role: buyer

Illustrative response:

{
  "items": [
    {
      "id": 1,
      "product_id": 1,
      "quantity": 2,
      "product": {},
      "unit_price": "12.50",
      "subtotal": "25.00"
    }
  ],
  "total_items": 1,
  "total_quantity": 2,
  "total_price": "25.00"
}

Preserve existing CartRead and CartItemRead
response contracts.

### Update Cart Quantity

PATCH /buyer/cart/items/{cart_item_id}

Status: Proposed.

Role: buyer

Request:

{
  "quantity": 3
}

The quantity replaces the current quantity.

It is not an additional quantity.

Return the updated cart item.

Reject zero, negative or unavailable quantities.

### Remove Cart Item

DELETE /buyer/cart/items/{cart_item_id}

Status: Proposed.

Role: buyer

Response:

HTTP 204 No Content

Only the authenticated cart owner may
modify or remove a cart item.

## 9. Checkout Contract

Responsible Modules:

- Shopping Cart and Checkout
- Order Management and Tracking

The checkout frontend belongs to the cart module.

The order creation backend belongs to
the order management module.

Use a single order creation endpoint.
Do not create duplicate checkout APIs.

### Create Order

POST /buyer/orders

Status: Proposed.

Role: buyer

Required Header:

Idempotency-Key: UNIQUE_CHECKOUT_IDENTIFIER

Proposed request:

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

TEST_PAYMENT is a proposed development-only method.
The team must confirm the supported methods.

Never collect actual card details for this method.

The frontend must not send authoritative:

- buyer_id
- seller_id
- unit prices
- order totals
- stock deductions
- payment success status

The backend must calculate all financial
and inventory information using trusted data.

Proposed response:

{
  "id": 101,
  "status": "PENDING",
  "payment_status": "NOT_PAID",
  "total_price": "25.00",
  "created_at": "2026-12-09T08:00:00Z",
  "fulfillments": []
}

Response:

HTTP 201 Created

Repeated requests with the same buyer and
idempotency key must not create duplicate orders.

A reused key with conflicting request data
must return an appropriate conflict response.

## 10. Order Transaction Requirements

Order creation must:

1. Authenticate the buyer.
2. Validate the delivery information.
3. Lock or coordinate the buyer's cart.
4. Validate that the cart is not empty.
5. Lock relevant product inventory records.
6. Revalidate product availability and stock.
7. Calculate authoritative order totals.
8. Create the parent order.
9. Create seller-specific fulfillments.
10. Create order item snapshots.
11. Deduct purchased stock.
12. Clear successfully purchased cart items.
13. Commit the database transaction.

Any failure must roll back all related changes.

Use a consistent locking order to reduce deadlocks.

## 11. Buyer Order APIs

Responsible Module:
Order Management and Tracking

### Buyer Order History

GET /buyer/orders

Status: Proposed.

Role: buyer

Return only orders owned by the authenticated buyer.

Proposed response:

{
  "items": [],
  "total": 0,
  "page": 1,
  "page_size": 20
}

### Buyer Order Details

GET /buyer/orders/{order_id}

Status: Proposed.

Role: buyer

Return:

- Order ID
- Order creation timestamp
- Overall order status
- Payment status
- Original purchase total
- Delivery information
- Seller fulfillments
- Purchased item snapshots

Buyers must not access another buyer's orders.

## 12. Seller Order APIs

Responsible Module:
Order Management and Tracking

### Seller Orders

GET /seller/orders

Status: Proposed.

Role: seller

Return seller-specific fulfillments containing
only products belonging to the authenticated seller.

### Seller Order Details

GET /seller/orders/{fulfillment_id}

Status: Proposed.

Role: seller

Return:

- Fulfillment ID
- Parent order ID
- Seller-owned order items
- Relevant delivery information
- Fulfillment status
- Seller subtotal
- Order creation timestamp

Do not expose other sellers' private order data.

### Update Fulfillment Status

PATCH /seller/orders/{fulfillment_id}/status

Status: Proposed.

Role: seller

Request:

{
  "status": "CONFIRMED"
}

Return the updated seller fulfillment.

Backend must validate ownership and
allowed status transitions.

## 13. Fulfillment Status Contract

Supported proposed statuses:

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

Invalid transitions return HTTP 409.

Cancellation must restore inventory exactly once.

Status update and inventory restoration must
occur within the same database transaction.

The overall parent order status must be
derived from seller fulfillment statuses.

Proposed aggregate rules:

- All pending: PENDING
- All cancelled: CANCELLED
- All delivered: DELIVERED
- All non-cancelled shipped or delivered: SHIPPED
- Mixed active progress: PROCESSING
- All terminal with delivered and cancelled:
  PARTIALLY_CANCELLED

Evaluate terminal conditions before
non-terminal aggregate conditions.

Finalize these rules with the database plan.

## 14. Payment Contract

Live payment gateway integration is deferred.

Proposed payment statuses:

- NOT_PAID
- TEST_CONFIRMED

TEST_CONFIRMED represents a simulated payment
only, not a real financial transaction.

Do not mark a real payment as successful
without verified payment-provider confirmation.

Payment and fulfillment statuses must
remain separate.

## 15. Error Responses

Preserve standard FastAPI error responses.

Example business error:

{
  "detail": "Requested quantity exceeds available stock"
}

Pydantic validation errors may contain
a structured detail array.

Frontend error handling must support both formats.

HTTP Status Codes:

200 - Successful request
201 - Resource created
204 - Successful deletion without response body
401 - Missing or invalid authentication
403 - Insufficient role permissions
404 - Resource not found
409 - Conflict or invalid state transition
422 - Request validation failure
500 - Unexpected internal error

For resources owned by another user,
return 404 where appropriate to avoid
revealing private resource existence.

Never expose database credentials,
stack traces or authentication secrets.

## 16. API Ownership

Seller Product Management:

- /seller/products
- /seller/products/{product_id}
- /seller/products/{product_id}/availability
- Existing seller dashboard improvements

Buyer Marketplace:

- /products
- /products/{product_id}
- Catalogue frontend API adapter

Shopping Cart and Checkout:

- /buyer/cart
- /buyer/cart/items
- /buyer/cart/items/{cart_item_id}
- Checkout frontend
- Order creation API consumer

Order Management:

- /buyer/orders
- /buyer/orders/{order_id}
- /seller/orders
- /seller/orders/{fulfillment_id}
- /seller/orders/{fulfillment_id}/status

Shared authentication and application routing
require coordinated changes.

## 17. Integration Requirements

- Existing API behavior must be inspected first.
- Backend schemas and frontend adapters must agree.
- Endpoint names must remain consistent.
- New endpoints require automated tests.
- Request and response examples must be updated
  when implementation changes.
- Use isolated database records during testing.
- Validate both buyer and seller ownership.
- Never silently introduce incompatible contracts.
- Do not duplicate API implementations.

## 18. Definition of Done

An API is complete only when:

- The endpoint is implemented.
- Request validation is implemented.
- Authorization is enforced.
- Response schema is defined.
- Error conditions are handled.
- Relevant tests are executed.
- Frontend integration is verified where required.
- Actual behavior matches documentation.

## 19. Document Status

Existing endpoints are based on the reviewed
repository baseline.

New endpoints and order contracts are proposed
Sprint 2 development agreements.

Follow the accepted decisions below. Confirm open implementation
details, including the denomination of existing product amounts, with
the team before changing shared contracts.

Examples are illustrative and are not evidence
of implemented functionality.

Keep this document synchronized with the
actual implementation.


## 20. Accepted Sprint 2 Contract Decisions

Status: Accepted
Decision Date: 2026-12-09

This section aligns the API contracts with
the accepted decisions in docs/DECISIONS.md.

Where earlier proposed contracts conflict
with this section, follow the accepted decisions.

### Currency

- Configured MVP currency: USD.
- Verify existing product price semantics.
- Do not silently reinterpret or convert prices.
- Use Decimal for server-side calculations.
- Store currency in order snapshots.

### Payment

Supported payment method:

TEST_PAYMENT

Supported payment statuses:

- NOT_PAID
- TEST_CONFIRMED

Default status: NOT_PAID.

All test payments must be clearly identified
as simulations.

### Canonical Product Model

Use the existing single pack-size product model.

Add the agreed is_active field through
the coordinated migration.

Do not introduce product variants.

### Marketplace Access

Existing product APIs require authenticated
buyer access.

Preserve existing JWT authentication.

### Order Creation

Endpoint:

POST /buyer/orders

Required header:

Idempotency-Key

Member 03 owns checkout frontend integration.
Member 04 owns order creation backend logic.

### Aggregate Order Status

Evaluate fulfillment statuses in this order:

1. All cancelled: CANCELLED
2. All delivered: DELIVERED
3. All terminal, with delivered and cancelled:
   PARTIALLY_CANCELLED
4. All pending: PENDING
5. All confirmed: CONFIRMED
6. All non-cancelled shipped or delivered: SHIPPED
7. Any other valid combination: PROCESSING

An order must contain at least one fulfillment.

### Data Integrity

- Calculate prices on the backend.
- Deduct stock during successful order creation.
- Do not reserve stock during cart operations.
- Restore stock exactly once on valid cancellation.
- Prevent duplicate order creation.
- Enforce buyer and seller resource ownership.

### Integration Mode

Use VITE_DATA_MODE=api for final integration.

Never silently substitute mock data when
actual backend requests fail.

### Decision Authority

Follow docs/DECISIONS.md for accepted
architecture decisions.

Report any remaining contract conflicts
before implementing affected functionality.
