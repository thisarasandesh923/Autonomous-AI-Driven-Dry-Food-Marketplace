# Sprint 2 integration checkpoint

## Baseline and stage

Stage 00 identified the integration findings below. Stage 01 verified local tooling and isolated the prior Seller cluster's credential blocker. Stage 02 prepared a new database and repaired the test infrastructure. Stage 03 requires approval.

- Branch `integration/sprint2-final` remains at baseline `2acfc278c8c7a208db222938fcda31b260787243`, matching local `origin/develop/sprint-2`. The baseline includes seller PR #6, buyer PR #7, cart merge `111a4d5`, and orders PR #9. Stage 00 reviewed merge resolutions `44dcf08` and `c4c9ba2`.
- Main release history includes accidental merge `ba95fe5`, revert `4f226a2`, and revert PR merge `ae32314`. The local `origin/main` tree matches `1e40c0de950f0f51d1a88e7155dcf89e93635d4e`.
- Integration test prices are explicitly USD. Existing prices require denomination verification before relabeling or conversion. `TEST_PAYMENT` remains simulated and returns `NOT_PAID`.

| ID | Priority | Status |
| --- | --- | --- |
| INT-01 | P0 | Verified. The SQLite fixture redirects every engine reference and rejects access to the original engine. Regression covers health, checkout, buyer orders, and seller fulfillment. |
| INT-02 | P0 | Verified. Fresh users bootstrap and migrations 001–003, a populated 002-to-003 upgrade, and real Chrome workflows passed. |
| INT-03 | P1 | Open. Checkout recovery is hidden when new cart items are present after an ambiguous submission. |
| INT-04 | P1 | Open. Seller product creation lacks the PostgreSQL integer upper bound for initial stock. |
| INT-05 | P1 | Open. Seller, catalogue, cart, and order currency labels differ. |
| INT-06 | P1 | Verified. Guards check live PostgreSQL identity before fixture writes and cleanup. Adversarial regressions cover mismatched target identity, changed cleanup target, and inherited `PG*` overrides. |
| INT-07 | P1 | Verified. The runner starts a dedicated API-mode Vite instance. The demo-mode probe was rejected before startup, and the Chrome scenario verified the seller-created product in the real catalogue response. |
| INT-08 | P2 | Open. The seller dashboard has competing Orders links. |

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

Stage 03 should address INT-03 and INT-04 first. Verify that replay cannot place a new order from the buyer's changed cart and that out-of-range stock is rejected without inserting a product. Then align the verified USD display and seller Orders navigation under INT-05 and INT-08 before the final system run.
