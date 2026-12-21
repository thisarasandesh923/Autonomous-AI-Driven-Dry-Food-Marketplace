# Sprint 2 integration checkpoint

## Baseline and stage

Stage 00 identified the integration findings below. Stage 01 verified local tooling and identified the prior Seller cluster's credential blocker. Stage 02 prepared a new database and repaired the test infrastructure. Stage 03 stabilized and verified the approved application flows. Approval is pending for the next stage.

- Branch `integration/sprint2-final` started at baseline `2acfc278c8c7a208db222938fcda31b260787243`, matching local `origin/develop/sprint-2`. The baseline includes seller PR #6, buyer PR #7, cart merge `111a4d5`, and orders PR #9. Stage 00 reviewed merge resolutions `44dcf08` and `c4c9ba2`. The approved Stage 02 checkpoint is `d5087d5`, with only the 15 reviewed files. Stage 03 changes remain unstaged.
- Main release history includes accidental merge `ba95fe5`, revert `4f226a2`, and revert PR merge `ae32314`. The local `origin/main` tree matches `1e40c0de950f0f51d1a88e7155dcf89e93635d4e`.
- Integration test prices are explicitly USD. Existing prices require denomination verification before relabeling or conversion. `TEST_PAYMENT` remains simulated and returns `NOT_PAID`.

| ID | Priority | Status |
| --- | --- | --- |
| INT-01 | P0 | Verified. The SQLite fixture redirects every engine reference and rejects access to the original engine. Regression covers health, checkout, buyer orders, and seller fulfillment. |
| INT-02 | P0 | Verified. Fresh users bootstrap and migrations 001–003, a populated 002-to-003 upgrade, and real Chrome workflows passed. |
| INT-03 | P1 | Runtime verified. Account-scoped pending checkout survives reload, authentication expiry, and cart changes. Recovery uses the original delivery and key with the replay-only header. A 404 restores explicit confirmation. |
| INT-04 | P1 | Runtime verified. The seller API validates the PostgreSQL INTEGER stock range before insert. Rejected values leave no product rows. |
| INT-05 | P1 | Runtime verified for the USD-denominated integration data. Currency labels are configured for seller pricing and read from persisted currency for order screens. Historical product denominations are unverified. |
| INT-06 | P1 | Verified. Guards check live PostgreSQL identity before fixture writes and cleanup. Adversarial regressions cover mismatched target identity, changed cleanup target, and inherited `PG*` overrides. |
| INT-07 | P1 | Verified. The runner starts a dedicated API-mode Vite instance. The demo-mode probe was rejected before startup, and the Chrome scenario verified the seller-created product in the real catalogue response. |
| INT-08 | P2 | Runtime verified. Manage fulfillments opens the live order workspace; Order summary is a dashboard link. Mobile, keyboard, and authorization checks passed. |

## Final Integration environment

- PostgreSQL `17.11`, `D:\postgresql\bin\postgres.exe`, system identifier `7717692804364915296`. The live server confirmed data directory `E:\Sprint_2\DryLeaf-Seller\backend\.venv\dryleaf-final-integration-pg17\data`, loopback host and host address `127.0.0.1`, port `55433`, database `dryleaf_sprint2_integration`, and application role `dryleaf_integration_local`.
- The live HBA check confirmed loopback SCRAM-SHA-256 and a wrong password was rejected. The application role cannot create roles, databases, or objects in `public`. Limited settings and control-file queries support identity checks. Schema tests use unique schemas in the one approved database, while browser scenarios use its `public` schema. No extra test databases were created.
- Newly generated credentials are in the Git-ignored cluster root protected by Windows ACLs for the creating sandbox account and SYSTEM. The earlier DPAPI credential and old Seller cluster were untouched. The runner scrubs inherited `PG*`, disables dotenv, and gives Vite and Playwright explicit API-mode settings. The previous PostgreSQL Windows service remained stopped.
- Python `3.14.0`, Node `24.12.0`, npm `11.6.2`, and Playwright `1.64.1` ran with the installed Chrome channel. FastAPI listened at `127.0.0.1:8000` and the dedicated Vite process at `127.0.0.1:55173`. No dependencies were upgraded.

## Changed files and verification

- Database harness and guards: `backend/tests/init_final_postgres.ps1`, `backend/tests/final_postgres.py`, `backend/tests/final_integration_api.py`, and `backend/tests/postgres_fullstack.py`.
- Backend test isolation and coverage: `backend/tests/live_api.py`, `backend/tests/test_live_api_isolation.py`, `backend/tests/test_final_postgres.py`, `backend/tests/test_cart_postgres.py`, and `backend/tests/test_orders.py`.
- Browser config and evidence: `frontend/playwright.postgres.config.js`, `frontend/e2e/orders-integration.spec.js`, and `frontend/e2e/seller-postgres.spec.js`.
- Handoff: `ORDER_INTEGRATION.md`, `SELLER_INTEGRATION.md`, and this checkpoint. Application source, migrations, and API contracts remained unchanged.

| Command | Result |
| --- | --- |
| `backend/.venv/Scripts/python.exe -B backend/tests/postgres_fullstack.py --mode pytest` | 132 passed, zero skipped or failed. Includes SQLite isolation, PostgreSQL safety, fresh schema comparison, populated upgrade, concurrency, and rollback. |
| `backend/.venv/Scripts/python.exe -B backend/tests/postgres_fullstack.py --mode browser` with `PLAYWRIGHT_CHANNEL=chrome` | 14 live browser scenarios passed against the dedicated PostgreSQL target. Direct SQL confirmed one order, one fulfillment, one item for two packs, USD 25.00, an empty cart, and stock reduced from six to four. Seller cancellation restored stock to six. |
| `node node_modules/playwright/cli.js test e2e/cart.spec.js` in API mode | 1 passed. This route-mocked mobile scenario ran separately from the PostgreSQL harness. |
| Playwright config `--list` with `VITE_DATA_MODE=demo`; `npm run lint` | Demo mode was rejected before startup. ESLint passed. |

The first backend run exposed an incorrect test adapter reference after fixture consolidation. Restoring the cart router's actual lock alias fixed it. The first live browser run passed its assertions and needed manual cleanup of the owned Vite process on Windows. The runner now owns Vite startup and teardown directly. The backend suite emitted a Starlette TestClient deprecation warning. Broad frontend unit and production-build checks were outside this Stage 02 verification.

## Stage 03 changes and verification

- Application: `backend/app/schemas/product.py`; `frontend/src/features/cart/CartProvider.jsx`; `frontend/src/pages/buyer/CartPage.jsx`; `frontend/src/pages/buyer/CheckoutPage.jsx`; `frontend/src/features/orders/OrderComponents.jsx`; `frontend/src/features/seller/components/SellerProductForm.jsx`; `frontend/src/features/seller/components/SellerSummaries.jsx`; `frontend/src/pages/seller/SellerProductsPage.jsx`; `frontend/src/layouts/SellerLayout.jsx`.
- Verification and startup: `backend/tests/final_postgres.py`; `backend/tests/postgres_fullstack.py`; `backend/tests/test_seller_products.py`; `frontend/src/features/cart/cart.test.jsx`; `frontend/e2e/orders-integration.spec.js`; `frontend/e2e/seller-integration.spec.js`.
- Handoff: `frontend/.env.example`, `ORDER_INTEGRATION.md`, and this checkpoint. The existing migrations and order contract were preserved. Out-of-range product stock now receives HTTP 422.
- The database runner reverified the live target and now pins the approved system identifier against the offline control file. The website can be started in guarded `--mode serve`. See the exact [local startup commands](../../ORDER_INTEGRATION.md#manual-website-startup).

| Verification | Stage 03 result |
| --- | --- |
| Guarded `--mode pytest` | 138 passed. Six PostgreSQL requests covered stock 0, 5, 2,147,483,647, 2,147,483,648, -1, and 1.5. Only the first three persisted. |
| Cart Vitest focus, then `npm test` | 26 cart tests passed in the focused run. The full suite passed 87 tests in 14 files. |
| Guarded `--mode browser` with Chrome | 15 passed. Lost-response recovery returned the same order ID after reload and a later cart addition. Repeated replay preserved stock and the new cart, and a different buyer received HTTP 404. A separate uncommitted attempt also returned 404 and required deliberate confirmation before a new order. |
| Live marketplace smoke | Seller UI created a USD 7.45 product. Buyer discovered it, updated to 3 packs, and placed one USD 22.35 order. PostgreSQL confirmed one fulfillment, one item, stock 8 to 5, and an empty cart. Seller confirmation appeared in buyer tracking. A separate cancelled order restored stock from 4 to 6. |
| Separate Chrome suites | 1 route-mocked mobile cart test and 6 demo browser tests passed. |
| `npm run lint`; `npm run build` | Both passed. |
| Guarded `--mode serve` | Verified storefront HTTP 200, API database health, and clean shutdown on Enter. |

The first Stage 03 live run found an entry-time cart refresh could reset a quantity edit. Cart and checkout now begin that refresh before paint. The final Chrome smoke test asserted the actual PATCH quantity and the authoritative totals. Recovery stores a buyer-scoped key and delivery fingerprint for the current browser session. Buyers reenter the original delivery rather than storing delivery details in the browser.

Next stage: obtain approval for broader final system verification and release readiness. Verify the denomination of non-test listing data before enabling the USD price label outside the integration environment.

## Windows operator access

- The stopped cluster was owned by `CodexSandboxOffline` and its ACL limited access to that account and SYSTEM. Added `LAPTOP-JS4RHB10\thisara sandesh` with root-only Read & Execute, inherited Modify under `data`, Read and Write on `postgres.log`, and Read on `app.password` and `jwt.secret`. Verified representative inherited data-file ACLs and both original Full Control entries. The owner, `admin.password` ACL, HBA, and cluster system identifier remained in place.
- `--mode serve` now verifies the existing schema and SCRAM configuration with the application role. The runner checks the effective HBA path and approved file fingerprint, and checks that SCRAM rejects an incorrect password. The administrator credential is used by the provisioning and regression modes. Manual commands and a credential-read check are in the [local runbook](../../ORDER_INTEGRATION.md#manual-website-startup).
- Under `CodexSandboxOffline`, `--mode serve` returned storefront HTTP 200, verified the API's PostgreSQL connection, and stopped cleanly on Enter with access to `admin.password` blocked by the smoke test. The HBA guard rejected a different path and a mismatched fingerprint. All 138 backend tests passed. The new ACLs were verified from the Codex account. The normal account's credential-read and startup checks still need to run in its own non-elevated session.

## Stage 04E.2 Docker PostgreSQL addendum

This addendum records the current `feature/sprint2-marketplace-ux` checkout. It supersedes the earlier PostgreSQL-unavailable blocker above for this workspace only; the native Final Integration workflow and its guards remain unchanged. The Docker target is independently approved and does not adopt or modify the prior native cluster.

- Target: PostgreSQL 17.11, pinned image digest `sha256:996e9dc583ba9f0265a2c75547a9c95fb22c251e394749cab205a0a00e1856a1`, `127.0.0.1:55433`, system identifier `7717951785901502502`, Compose project `dryleaf-marketplace-pg`, volume `dryleaf-marketplace-postgres-data`.
- `dryleaf_sprint2_integration` is isolated for test execution; `dryleaf_development` is used by local app startup. Explicit roles, revoked `PUBLIC CONNECT`, and guarded connectors prevent integration roles from reaching development data.
- The prior `.pytest_cache/` permission warning was resolved by ignoring `.pytest_cache/`; the cache contained no tracked project files. ACLs and contents were left untouched, and the Docker runner disables pytest's cache provider.
- Backend Pytest: 148 passed, with one pre-existing Starlette/httpx deprecation warning. PostgreSQL-backed Chrome: 35 passed. Frontend Vitest: 104 passed across 14 files. ESLint, production build, and changed-file Prettier checks passed.
- Persistence mode passed four browser refresh checks through frontend restart, backend restart, and Compose stop/start; both synthetic development accounts and their product remained available, and the approved database identity and volume were unchanged.
- The full Prettier check still reports 55 untouched baseline frontend files. Cross-member reviews remain outstanding. No application schema/migration or dependency changes, push, or merge were made.

See the [Docker PostgreSQL setup](./DOCKER_POSTGRES_SETUP.md) and [operator commands](../../ORDER_INTEGRATION.md#docker-postgresql-development-and-integration-target). The previous Stage 04E pending action has been completed for this Docker target; broader release readiness and member reviews are still pending.


## Gmail recovery

See the [private setup guide](GMAIL_SMTP_SETUP.md) and [local verification record](PASSWORD_RECOVERY_VERIFICATION.md). Gmail delivery awaits fresh credentials and private inbox verification.