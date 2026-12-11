# Order integration

Apply [migration 003](backend/migrations/003_create_orders_and_fulfillments.sql) after 001 and 002 with `psql -v ON_ERROR_STOP=1 -1 -f backend/migrations/003_create_orders_and_fulfillments.sql`. The application registers the order models when it loads the order router. The existing users bootstrap remains separate.

## Member 03 checkout handoff

- Submit the delivery object and `payment_method: "TEST_PAYMENT"` to `POST /buyer/orders` using the existing authentication context: `request('POST', '/buyer/orders', { body, idempotencyKey })`. The API client sends `Idempotency-Key` and CORS allows it.
- Generate a key such as `crypto.randomUUID()` per logical attempt. Keep it on retries with the same delivery and method. Use a new key when starting a different checkout. Both creation and successful replay return HTTP 201 with the same persisted ID and purchase amounts. Replays include the latest fulfillment status. Reusing the same key with a changed request returns 409.
- On HTTP 201, the cart provider refreshes `GET /buyer/cart` and checkout navigates to `/buyer/checkout/confirmation/${response.id}`. Confirmation reloads via the owner-scoped order API and links to `/buyer/orders/${response.id}`. Checkout conflicts return 409 and validation returns 422. Failed submissions preserve the form and cart state.
- Checkout keeps the pending key and delivery fingerprint in the current browser session under the buyer's account. After a lost response, choose **Recover checkout** and reenter the original delivery information, even if you have added new items since. The form sends the original key with `Idempotency-Replay-Only: true`. A successful replay retrieves the original order and preserves the current cart. A 404 allows the buyer to review the cart and explicitly confirm a new order.

- Every cart writer must call `app.db.locks.lock_buyer(session, buyer_id)` before inspecting or mutating the cart in that transaction. Lock relevant product rows by ascending ID before locking cart rows. Add, quantity updates, removals, and checkout already use the same locking helpers.
- Use `VITE_DATA_MODE=api` in integrated environments. Buyer and seller order screens use authenticated live APIs.

## API and inventory behavior

`GET /buyer/orders` and `GET /seller/orders` return `{ items, total, page, page_size }`. The seller list accepts an optional fulfillment `status`. Buyer details use an order ID and seller details and status updates use a fulfillment ID. Owner mismatches return 404. Payment is recorded as `NOT_PAID` with method `TEST_PAYMENT`. Checkout snapshots the existing decimal prices at face value in the accepted MVP currency USD. Confirm any imported catalogue prices represent USD before using them for checkout.

Cancellation is a status update available to the assigned seller during PENDING and CONFIRMED. A row lock serializes status updates, and product locks serialize stock restoration against checkout and other inventory writes. Orders retain their original totals. Shipping progress is updated manually by sellers.

## Docker PostgreSQL development and integration target

Stage 04E.2 adds a separate, persistent Docker PostgreSQL target for this checkout. It does not replace the native PostgreSQL workflow documented below. See the [complete Docker setup and verification record](docs/integration/DOCKER_POSTGRES_SETUP.md).

Run from the repository root in a non-elevated Windows PowerShell:

```powershell
Set-Location -LiteralPath 'D:\projects\DryLeaf-Buyer'

# First run provisions the pinned PostgreSQL image and initializes existing migrations.
& .\backend\scripts\start_marketplace.ps1 -Mode provision
& .\backend\scripts\start_marketplace.ps1 -Mode verify

# Start local API and Vite against the persistent development database.
& .\backend\scripts\start_marketplace.ps1 -Mode serve
```

Open `http://127.0.0.1:5173`. Press Ctrl+C to stop the API and Vite. Stop PostgreSQL separately, without removing its data, using `& .\backend\scripts\start_marketplace.ps1 -Mode stop`. The Docker-backed backend and browser checks are:

```powershell
& .\backend\scripts\start_marketplace.ps1 -Mode pytest
$env:PLAYWRIGHT_CHANNEL = 'chrome'
& .\backend\scripts\start_marketplace.ps1 -Mode browser
& .\backend\scripts\start_marketplace.ps1 -Mode persistence
```

The approved Docker target uses PostgreSQL 17.11 at `127.0.0.1:55433`, system identifier `7717951785901502502`, integration database `dryleaf_sprint2_integration`, development database `dryleaf_development`, and persistent volume `dryleaf-marketplace-postgres-data`. Credentials are generated and ACL-protected under `%LOCALAPPDATA%\DryLeaf\marketplace-postgres`. Do not expose those files or remove the volume. Replacing a container or cluster requires explicit identity review and reapproval. `pytest` disables the pytest cache provider and uses the isolated integration database.

## Manual website startup

The following instructions describe the existing native Final Integration target. They remain available and are not changed by the Docker workflow.

The Final Integration runner uses PostgreSQL 17.11, system identifier `7717692804364915296`, and database `dryleaf_sprint2_integration` at `127.0.0.1:55433`. Run this from a **non-elevated Windows PowerShell** under `LAPTOP-JS4RHB10\thisara sandesh` or the provisioning account `CodexSandboxOffline`. The runner checks the existing cluster identity, the approved SCRAM configuration, and the application role before serving traffic.

```powershell
Set-Location -LiteralPath 'E:\Sprint_2\DryLeaf-Seller'
$nodeDir = Join-Path $env:LOCALAPPDATA 'Author Software/nvm/installs/v24.12.0'
$env:Path = "$nodeDir;$env:Path"
& .\backend\.venv\Scripts\python.exe -B .\backend\tests\postgres_fullstack.py --mode serve
```

Open `http://127.0.0.1:55173` after the ready message. Press **Enter** in the runner terminal to stop Vite, FastAPI, and the integration PostgreSQL process. To check PostgreSQL status afterward:

```powershell
& 'D:\postgresql\bin\pg_ctl.exe' status -D 'E:\Sprint_2\DryLeaf-Seller\backend\.venv\dryleaf-final-integration-pg17\data'
```

The normal account has Read & Execute on the cluster root only, inherited Modify in `data`, Read and Write on `postgres.log`, and Read on `app.password` and `jwt.secret`. These files are ACL-protected and Git-ignored. They are readable by the authorized runner account without DPAPI. The normal account has no grant on `admin.password`. Normal website startup uses the application role and checks the pre-provisioned schema. The filesystem grant makes this account a trusted operator of this disposable cluster.

If startup reports Access Denied, confirm the current account with `whoami.exe` and check that it can open the required files without printing their contents:

```powershell
$cluster = 'E:\Sprint_2\DryLeaf-Seller\backend\.venv\dryleaf-final-integration-pg17'
foreach ($name in 'app.password', 'jwt.secret') {
    $file = [IO.File]::OpenRead((Join-Path $cluster $name))
    $file.Dispose()
    "$name is readable"
}
```

## Tests

The guarded PostgreSQL Pytest and live browser modes still use `admin.password` for the test harness. Run them under the provisioning account with a compatible Node installation on `PATH` for the browser command. A replacement cluster requires a new identity check and approval.

```powershell
# SQLite and PostgreSQL API suites, including fresh and populated-upgrade schema checks
backend/.venv/Scripts/python.exe -B backend/tests/postgres_fullstack.py --mode pytest

# Real Chromium-channel browser tests against the verified database
$env:PLAYWRIGHT_CHANNEL = 'chrome'
backend/.venv/Scripts/python.exe -B backend/tests/postgres_fullstack.py --mode browser
```

Put a compatible Node and npm installation on the current process `PATH` for the browser command. The runner starts the normal FastAPI routes with verified database connections on `127.0.0.1:8000`. It starts a fresh Vite instance on `127.0.0.1:55173` with `VITE_DATA_MODE=api`, `VITE_API_URL=http://127.0.0.1:8000`, and `VITE_MARKETPLACE_CURRENCY=USD` for synthetic USD listings. The browser suite checks that a seller-created listing appears in the live catalogue, then verifies cart, checkout, and fulfillment against persisted data. The route-mocked mobile `cart.spec.js` remains a separate browser regression.
