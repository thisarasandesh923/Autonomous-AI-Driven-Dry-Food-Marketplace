# Seller workspace integration

The authenticated `/seller/dashboard` screen now reads the actual FastAPI
`GET /seller/dashboard` response. Its existing bearer client and role guard are
reused. `/demo/seller/dashboard` remains an explicitly separate frontend preview.
The workspace does not run migrations or use demonstration data for real
seller operations.

## Product management

| Seller route | API and behavior |
| --- | --- |
| `/seller/dashboard` | Existing authenticated dashboard and inventory overview. |
| `/seller/products` | Lists the seller's active and inactive products with `GET /seller/products`. Activation and confirmed deactivation use `PATCH /seller/products/{id}/availability` and reconcile the server response in place. |
| `/seller/products/new` | Validates product details and creates the product with `POST /seller/products`. |
| `/seller/products/{id}/edit` | Loads the product from the owner-scoped list on direct navigation. Sends only changed, editable fields to `PATCH /seller/products/{id}`. Blank nullable fields can be cleared; stock remains read-only. |

The seller service uses the shared authenticated request function for GET,
POST and PATCH. Public login and registration and existing authenticated GET
callers retain their prior interfaces. A 401 clears the session only if the
failed request used the still-current token; a 403 does not. Seller requests
retain backend field names for validation errors. CORS now permits PATCH from
the existing configured origins, with the existing Content-Type and
Authorization header allowlist.

Product prices remain decimal strings. The seller UI does not add a currency
symbol while existing stored denominations are unverified. Stock adjustments
and permanent deletion are not available.

## Response and ownership

The existing `message` and `user` fields are retained. The response also contains:

- `snapshot_at`: UTC snapshot time; `is_demo: false`.
- `inventory`: the seller's actual `ProductRead` records, ordered by ID.
- `summary.total_products`: count of those records, including zero-stock products.
- `summary.available_packs`: sum of their stored `stock_quantity` values. This is
  recorded inventory, not an invented reservation or order-adjusted balance.
- `profile`, `orders`, `forecast`, and unsupported summary metrics: `null`.
- `unavailable`: explanations for missing business profiles, approvals, currency,
  restock thresholds, revenue, orders and forecasts.

The server filters by the authenticated account ID. A supplied `seller_id` query
parameter cannot change ownership. Missing/invalid tokens receive 401; buyers
receive 403. The response excludes password hashes and other accounts' records.

The current product schema has a single `pack_size`, decimal `price`, and
`stock_quantity`, not variants or approval fields. The live inventory renders
those values directly. It does not label products approved/pending, assign USD,
or invent low-stock thresholds. Demo variant rendering remains supported only
for the explicit preview data.

## Run with your configured backend

From `backend/`, using Python 3.12 or another supported interpreter:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
# Configure .env using .env.example; preserve existing credentials.
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Use an authorized local database with the existing `users` table and
migrations 001 and 002 applied. The dashboard remains a read-only overview;
product actions are in **My Products** and **Add Product**.

From `frontend/`, with dependencies installed:

```powershell
npm run dev -- --port 5173 --strictPort
```

Set `VITE_API_URL` for a non-default API origin. Sign in with a seller account at
`http://127.0.0.1:5173/login`; the application routes to `/seller/dashboard`.
That protected screen always uses the real API, including in development demo
mode. Buyer catalogue integration is separate and is not changed by this task.
If Windows reserves port 5173, use a free loopback port (55173 was verified
locally); configure the Playwright base URL, Vite command, and backend
`CORS_ORIGINS` to match that origin.

## Isolated verification

```powershell
# backend/
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
.\.venv\Scripts\python.exe -m uvicorn tests.live_api:app --host 127.0.0.1 --port 8001
```

The test server redirects all existing database-using routers to temporary SQLite.
It never writes to PostgreSQL. The browser tests create their own test accounts
and products through the real authentication and seller-product APIs.

```powershell
# frontend/, with the isolated API running in another terminal
npm run build
npm run lint
npm test
$env:PLAYWRIGHT_CHANNEL = 'chrome'
$env:DRYLEAF_LIVE_API = 'http://127.0.0.1:8001'
npm run test:e2e -- seller-integration.spec.js auth-integration.spec.js
```

The older `marketplace.spec.js` suite expects a different seeded catalogue and
variant contract. It is not the integration suite for the current backend.
Real PostgreSQL connectivity and production data still need deployment verification.

## Cross-member handoff

- **Buyer catalogue (Member 02):** availability is editable in the seller
  workspace but does not yet filter buyer discovery. Distinguish inactive
  products from active products with zero stock.
- **Cart and checkout (Member 03):** deactivation preserves existing cart
  lines. Coordinate user feedback and revalidate availability, price and stock
  at checkout.
- **Orders (Member 04):** keep product references and purchase-time snapshots.
  Coordinate stock adjustment semantics with order deductions and cancellation
  restoration before enabling seller stock writes.
