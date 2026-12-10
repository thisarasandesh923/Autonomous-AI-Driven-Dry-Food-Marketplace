# Order integration

Apply [migration 003](backend/migrations/003_create_orders_and_fulfillments.sql) after 001 and 002 with `psql -v ON_ERROR_STOP=1 -1 -f backend/migrations/003_create_orders_and_fulfillments.sql`. The application registers the order models when it loads the order router. The existing users bootstrap remains separate.

## Member 03 checkout handoff

- Submit the delivery object and `payment_method: "TEST_PAYMENT"` to `POST /buyer/orders` using the existing authentication context: `request('POST', '/buyer/orders', { body, idempotencyKey })`. The API client sends `Idempotency-Key` and CORS allows it.
- Generate a key such as `crypto.randomUUID()` per logical attempt. Keep it on retries with the same delivery and method. Use a new key when starting a different checkout. Both creation and successful replay return HTTP 201 with the same persisted ID and purchase amounts. Replays include the latest fulfillment status. Reusing the same key with a changed request returns 409.
- On HTTP 201, the cart provider refreshes `GET /buyer/cart` and checkout navigates to `/buyer/checkout/confirmation/${response.id}`. Confirmation reloads via the owner-scoped order API and links to `/buyer/orders/${response.id}`. Checkout conflicts return 409 and validation returns 422. Failed submissions preserve the form and cart state.
- Checkout saves the pending key and delivery fingerprint in the current browser session. If a response is lost and the cart is empty after reload, reenter the same delivery information on checkout. The request includes `Idempotency-Replay-Only: true`, which can return the existing order or a 404 if no order was placed. It cannot create an order from items added in another tab.

- Every cart writer must call `app.db.locks.lock_buyer(session, buyer_id)` before inspecting or mutating the cart in that transaction. Lock relevant product rows by ascending ID before locking cart rows. Add, quantity updates, removals, and checkout already use the same locking helpers.
- Use `VITE_DATA_MODE=api` in integrated environments. Buyer and seller order screens use authenticated live APIs.

## API and inventory behavior

`GET /buyer/orders` and `GET /seller/orders` return `{ items, total, page, page_size }`. The seller list accepts an optional fulfillment `status`. Buyer details use an order ID and seller details and status updates use a fulfillment ID. Owner mismatches return 404. Payment is recorded as `NOT_PAID` with method `TEST_PAYMENT`. Checkout snapshots the existing decimal prices at face value in the accepted MVP currency USD. Confirm any imported catalogue prices represent USD before using them for checkout.

Cancellation is a status update available to the assigned seller during PENDING and CONFIRMED. A row lock serializes status updates, and product locks serialize stock restoration against checkout and other inventory writes. Orders retain their original totals. Shipping progress is updated manually by sellers.

## Tests

Run `python -m pytest` from `backend`. Set `DRYLEAF_ORDERS_TEST_DSN` to a dedicated loopback PostgreSQL database named `dryleaf_orders_test` (or `dryleaf_orders_test_<suffix>`) using a `postgresql+psycopg` URL and explicit port to run the PostgreSQL cases. Tests apply migrations in a fresh disposable schema per case.

Run `npm test`, `npm run lint`, and `npm run build` from `frontend`. With a migrated, disposable PostgreSQL database and a local API process, set `VITE_API_URL` and `DRYLEAF_LIVE_API` to that API and run `npx playwright test e2e/orders-integration.spec.js`. The browser test submits the agreed checkout contract and verifies buyer and seller order screens.
