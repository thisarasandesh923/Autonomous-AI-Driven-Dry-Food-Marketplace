# DryLeaf public marketplace and onboarding

Stage 04B, Member 02, branch `feature/sprint2-marketplace-ux`. The working baseline is `adad929` and the prior integration checkpoint is `469327f`.

## Visitor journeys

| Journey | Before Stage 04B | Implemented |
| --- | --- | --- |
| First visit | The root opened the login form. Visitors had to know what DryLeaf offered. | The public home explains the marketplace, links four food categories, and describes purchasing and selling. Category links carry a catalogue filter. Product availability comes from the catalogue. |
| Buyer | Registration started with a generic form. Signing in typically returned the buyer to the dashboard. | Join as buyer preselects Buyer. A guest can choose a category, register, sign in and return to the same filter. Direct sign-in defaults to buyer overview. |
| Seller | New sellers needed to find the role field in the registration form. | Become a seller preselects Seller and explains listings, availability and fulfillment. Registration confirms that sign-in is required. The server-assigned seller role opens Seller Center even when the original destination was a buyer page. |
| Navigation and recovery | Account actions varied by screen and some controls had no destination. | One header exposes the destinations available to each role. The mobile menu supports keyboard selection, Escape and focus return. The missing-page link leads to home or the signed-in user's overview. |

## Design and shared changes

Forest green actions, warm ivory backgrounds, sage surfaces and gold accents distinguish navigation and content. DM Serif Display leads the page hierarchy and Inter handles form controls and body text. The landing and authentication pages reuse the existing pantry photograph, input and button components, feedback states and visible focus styles. Smaller screens collapse the main navigation and stack onboarding content. The homepage makes no inventory or verification claims.

The shared router and header use the existing JWT session, server role and cart context. The return destination is restricted to recognized internal buyer paths. The buyer dashboard relinquishes duplicate account controls to the header. Five catalogue and seller page components update browser titles. The new favicon reuses the leaf mark. The browser test edits account for role-first registration and the new navigation labels and disclosure.

### File manifest

Paths in each row are relative to the directory shown.

| Directory | Modified or added files |
| --- | --- |
| `frontend/` | `index.html` |
| `frontend/public/` | `dryleaf.svg` (new) |
| `frontend/src/app/` | `App.jsx`, `App.test.jsx`, `navigation.js` |
| `frontend/src/components/` | `BrandLogo.jsx` |
| `frontend/src/features/auth/` | `RegisterForm.jsx`, `useRegisterForm.js` |
| `frontend/src/layouts/` | `AuthLayout.jsx`, `BuyerLayout.jsx`, `SellerLayout.jsx`, `SiteHeader.jsx` (new) |
| `frontend/src/pages/` | `DashboardPage.jsx`, `HomePage.jsx` (new), `LoginPage.jsx`, `LoginPage.test.jsx`, `NotFoundPage.jsx`, `RegisterPage.jsx` |
| `frontend/src/pages/buyer/` | `CataloguePage.jsx`, `ProductDetailsPage.jsx` |
| `frontend/src/pages/seller/` | `SellerDashboardPage.jsx`, `SellerProductFormPage.jsx`, `SellerProductsPage.jsx` |
| `frontend/src/styles/` | `marketplace.css`, `tokens.css` |
| `frontend/e2e/` | `orders-integration.spec.js`, `register.spec.js`, `seller-integration.spec.js`, `seller-postgres.spec.js`, `storefront.spec.js` (new) |
| `docs/integration/` | `MARKETPLACE_UX_PLAN.md` (new) |

## Runtime and integration

Account creation consumes `POST /auth/register` with name, email, password and role. Login uses `POST /auth/login`, and restored sessions use `GET /auth/me`. Categories use the existing authenticated `GET /products?category=…` contract. There are no new API endpoints, dependencies, migrations or required environment variables.

1. To review with an isolated API, start the repository's disposable FastAPI harness from `backend` with `PYTHON_DOTENV_DISABLED=1` and `.venv/Scripts/python.exe -m uvicorn tests.live_api:app --host 127.0.0.1 --port 58001`.
2. From `frontend`, set `VITE_DATA_MODE=api` and `VITE_API_URL=http://127.0.0.1:58001`, then run `npm run dev -- --host 127.0.0.1 --port 5173 --strictPort`. Set `DRYLEAF_LIVE_API` to the same API origin and `PLAYWRIGHT_CHANNEL=chrome` to rerun `npx playwright test e2e/storefront.spec.js --output=test-results/stage04b`. Open the root URL to review the first-visit experience.
3. To review the standalone demo, restart Vite with `VITE_DATA_MODE=demo`. The catalogue and seller preview use their labeled demonstration data. Production catalogue access requires an authenticated buyer.
4. On the machine with the approved PostgreSQL target, follow the guarded integration runner in [Order integration](../../ORDER_INTEGRATION.md). Run its pytest and browser modes before signing off on checkout recovery, persisted orders, fulfillment and stock on this branch.

## Verification on Member 02's machine

| Check | Actual result |
| --- | --- |
| Full Vitest suite | 102 passed across 14 files. Includes role selection, protected routes, internal return destinations, unsafe redirect rejection and role-aware missing-page recovery. |
| ESLint and production build | ESLint exited successfully with zero warnings. Vite built 92 modules. |
| Chrome public, login and registration suites | 18 passed. A newly registered buyer signed in and received HTTP 200 for the intended filtered catalogue from the disposable FastAPI server. Keyboard, focus, validation, password visibility, enlarged text and reduced-motion checks passed. |
| Chrome role, seller and cart regression suites | 8 passed. Both roles registered, signed in, restored a JWT session, encountered a role guard and logged out through the real API. Five seller scenarios used the disposable API. The mobile cart scenario used explicitly intercepted HTTP fixtures. |
| Chrome live catalogue suite | 3 passed. Covered seller-created products, buyer discovery and cart persistence, role protection, and recovery from an offline API. |
| Chrome standalone demo suite | 6 passed, including catalogue history and the read-only seller preview. |
| Rendered public storefront | At 390, 768 and 1440 px the tests found no horizontal overflow, failed image loads, browser errors or automated accessibility violations in the audited views. |

All 35 selected browser scenarios passed. The actual FastAPI checks used a disposable SQLite database. The pinned PostgreSQL target from the integration checkpoint is unavailable on this machine, so the two guarded browser suites and PostgreSQL persistence/concurrency checks still require review on that target. No outstanding defect was observed in the verified Stage 04B paths.

## Browser evidence

Screenshots are local Playwright output under `frontend/test-results/stage04b/`. The directory is Git-ignored. These links open the images after the storefront test runs.

| Screen | Screenshot |
| --- | --- |
| Landing | [Desktop, 1440 px](../../frontend/test-results/stage04b/storefront-public-storefront-at-1440px-chromium/landing-1440.png) · [Tablet, 768 px](../../frontend/test-results/stage04b/storefront-public-storefront-at-768px-chromium/landing-768.png) · [Mobile, 390 px](../../frontend/test-results/stage04b/storefront-public-storefront-at-390px-chromium/landing-390.png) |
| Registration | [Buyer](../../frontend/test-results/stage04b/storefront-public-storefront-at-1440px-chromium/buyer-registration.png) · [Seller](../../frontend/test-results/stage04b/storefront-public-storefront-at-1440px-chromium/seller-registration.png) |
| Account access and navigation | [Login](../../frontend/test-results/stage04b/storefront-public-storefront-at-1440px-chromium/login.png) · [Mobile menu](../../frontend/test-results/stage04b/storefront-public-storefront-at-390px-chromium/mobile-navigation.png) |

## Follow-up after approval

Stage 04C should follow one buyer purchase from overview through filtered discovery, pack selection, cart, checkout, confirmation and order tracking. Coordinate cart and checkout changes with Member 03 and tracking with Member 04. Verify stock changes, lost-response recovery, duplicate submission protection and fulfillment visibility with the guarded PostgreSQL workflow.

## Stage 04C buyer shopping journey

The accepted Stage 04B file manifest matched the working tree. The branch passed the diff check, and the 31 reviewed files became local checkpoint `ab8a19e86efede30f1d9773a134465f40503d27c`. The changes below are the subsequent Stage 04C working tree.

| Screen | Buyer experience and data source |
| --- | --- |
| Overview | The authenticated buyer sees their name, a shopping action, cart lines, pack count and server total. The recent orders panel requests three orders and reads the full count from the paginated response. Newest listings come from the authenticated product catalogue. Cart, orders and discovery have independent loading, empty and retry states. |
| Catalogue and product | Small screens start with a closed filter panel. Applied filters can be removed individually. Seller discovery links retain the supported seller filter. Cards show pack price, stock and a View product action. Product details group available facts, explain missing allergen information and link back to the selected catalogue after a successful cart addition. Missing and unreadable images have a labeled fallback. |
| Cart | Buyers see the saved quantity, pack size, unit price, line subtotal and server total. Editing another line survives a refresh. The editor retains the last confirmed rows within the existing buyer session, and checkout eligibility uses the refreshed data. |
| Checkout and receipt | Cart review, delivery, test payment and confirmation are explicit. Recovery distinguishes the original delivery from the current cart. A successful receipt uses the persisted order ID, total, currency, aggregate status and payment status. It links to details, history and shopping. |
| History and tracking | The order summary identifies the original total, date, test payment and aggregate status. Each seller fulfillment has its own items, quantities, subtotal and progression or cancellation. Delivered and cancelled fulfillments can coexist in the same order. |

### Integration and owner review

The UI uses the existing JWT identity and authenticated product, cart, checkout and buyer order endpoints. The order list helper now accepts the API's optional `page_size`. The browser sends the existing idempotency key and replay-only header during recovery. Amounts on order pages use the persisted currency. Listing and cart prices use the existing optional currency setting. There are no new backend routes, migrations, dependencies or required environment variables.

- **Member 03 review requested.** Check cart draft retention across a second line update, stale cart handling at checkout, the separate recovery form and the replay-only path after a later cart addition. Review the cart provider, summary, purchase feedback and checkout pages.
- **Member 04 review requested.** Check the three-order dashboard query, receipt lookup after reload, aggregate status, cancelled fulfillment presentation and per-seller progress. Review the buyer order components and the multi-seller browser scenario.
- **Integration lead.** Run the existing guarded PostgreSQL pytest and browser modes on the pinned integration target before signing off on concurrency, inventory and checkout persistence. Owner approvals are pending. Stage 04D requires separate approval.

### Reproduction and evidence

1. From `backend`, set `PYTHON_DOTENV_DISABLED=1` and start `.venv/Scripts/python.exe -B -m uvicorn tests.live_api:app --host 127.0.0.1 --port 8000`. This repository harness creates a disposable SQLite database and guards access to the application database.
2. From `frontend`, set `VITE_DATA_MODE=api`, `VITE_API_URL=http://127.0.0.1:8000`, `DRYLEAF_LIVE_API=http://127.0.0.1:8000` and `PLAYWRIGHT_CHANNEL=chrome`. Run `npm run test:e2e -- e2e/buyer-journey.spec.js --trace=off --output=test-results/stage04c`. The scenario creates its own buyer, sellers and listings. It deliberately discards one successful HTTP response and serves one unreadable test image.
3. Open the [buyer screenshots directory](../../frontend/test-results/stage04c/buyer-journey-buyer-shops--ff98d-rder-and-tracks-two-sellers-chromium). It contains 27 PNGs, each named for the screen and viewport width. The nine screens are dashboard, catalogue, product details, cart, checkout, checkout recovery, confirmation, order history and tracking. Each was rendered at 390, 768 and 1440 px. The screenshots remain local and Git-ignored.
4. For the standalone demonstration, stop the API-mode frontend, set `VITE_DATA_MODE=demo` and run `npm run test:e2e -- e2e/frontend-demo.spec.js --output=test-results/stage04c-demo`.

The live browser test observed four purchased packs across two sellers for USD 40.00. After a lost response, the buyer added a pack to the new cart, reloaded and recovered the same order using its original key. The dashboard then showed one order and one pack still in the cart. Seller updates produced a delivered fulfillment and a cancelled fulfillment, and the buyer saw the aggregate status Partially cancelled. This run exercises actual FastAPI endpoints on SQLite. PostgreSQL lock behavior and persistence on the guarded target still require its dedicated run.

| Verification | Result |
| --- | --- |
| Full Vitest run | 103 passed across 14 files. Includes the distinction between order page length and the server's total count. |
| API-mode Chrome run | 30 passed across the buyer journey, marketplace, cart, role authentication, seller, storefront, login and registration suites. The mobile cart isolation test intercepts HTTP. The new multi-seller journey uses the actual API. |
| Standalone demo Chrome run | 6 scenarios passed. |
| Buyer rendering | All nine screens fit all three requested widths. Desktop automated accessibility checks passed on each. The mobile filter supported keyboard activation and focus return. The new journey recorded zero uncaught browser exceptions. |
| Full backend pytest with guarded PostgreSQL tests disabled | 116 passed, 22 skipped. One Starlette TestClient deprecation warning. The machine lacks the pinned integration cluster. |
| ESLint, production build and Git whitespace check | Passed. Vite built 92 modules. |

### Stage 04C file manifest

| Directory | Files |
| --- | --- |
| `frontend/src/pages/` | `DashboardPage.jsx` |
| `frontend/src/pages/buyer/` | `CataloguePage.jsx`, `ProductDetailsPage.jsx`, `CartPage.jsx`, `CheckoutPage.jsx` |
| `frontend/src/features/catalogue/components/` | `CatalogueFilters.jsx`, `ProductCard.jsx`, `ProductGallery.jsx`, `ProductInformation.jsx`, `ProductPurchasePanel.jsx` |
| `frontend/src/features/cart/` | `AddToCart.jsx`, `CartProvider.jsx`, `CartSummary.jsx`, `cart.test.jsx` |
| `frontend/src/features/orders/` | `api.js`, `OrdersPage.jsx`, `OrderDetailsPage.jsx` |
| `frontend/src/styles/` | `marketplace.css` |
| `frontend/src/app/` | `App.test.jsx` |
| `frontend/src/pages/seller/` | `SellerProductsPage.test.jsx` (buyer-role guard fixture now supplies the buyer dashboard contracts) |
| `frontend/e2e/` | `auth-integration.spec.js`, `buyer-journey.spec.js` (new), `marketplace.spec.js`, `orders-integration.spec.js` |
| `docs/integration/` | `MARKETPLACE_UX_PLAN.md` |

## Stage 04D Seller Center

The reviewed 25-file Stage 04C checkpoint is `e0c73e52492bc435b9732b1f6269b11031b02b32` on `feature/sprint2-marketplace-ux`, immediately after Stage 04B at `ab8a19e86efede30f1d9773a134465f40503d27c`. Stage 04D is implemented locally and awaits review. This checkpoint introduces no backend contracts, dependencies, database migrations or required runtime environment variables.

### Verified seller journey and API dependencies

- A guest followed **Become a seller**, registered with the seller role, signed in and published an active listing from **Add your first product**. Onboarding requires successful empty inventory and fulfillment responses. The live seller navigation links to Overview, My Products, Add Product and Fulfillments, shows the signed-in account and supports logout.
- The dashboard computes product counts from the complete inventory in authenticated `GET /seller/dashboard`. Inactive and zero-stock listings appear first. Pending fulfillments use the server total from `GET /seller/orders?status=PENDING&page=1&page_size=1`. Recent fulfillments use the first three records from the unfiltered endpoint. Each request has independent loading, error and retry handling.
- My Products searches the owned `GET /seller/products` collection and filters by active, inactive or zero stock. The forms use `POST /seller/products` for initial stock and listing details, `PATCH /seller/products/{id}` for changed metadata and `PATCH /seller/products/{id}/availability` for confirmed availability changes. Editing preserves decimal prices and excludes stock from the payload.
- Fulfillment list and detail use `GET /seller/orders` and `GET /seller/orders/{id}`. Permitted actions use `PATCH /seller/orders/{id}/status`. Seller views show the parent order reference, persisted items, quantities, prices and seller subtotal. Detail includes delivery information. The seller contract omits payment status. The UI reports that limitation. Any seller-scoped read-only payment status field needs separate contract approval.
- The browser test edited the listing price to USD 8.25 and placed two real synthetic orders, including a two-seller order. Checkout took stock from eight packs to six. The seller delivered one fulfillment and cancelled the other. The API returned seven packs afterward. A separate buyer session saw Delivered and Pending on the multi-seller order and Cancelled on the second order. A different seller received 404 for both read and update of the first seller's fulfillment. An invalid transition returned 409.
- Shared order pages select seller-specific presentation by role. Buyer regression coverage exercised cart edits, checkout recovery using the original key, later cart additions and partially cancelled multi-seller tracking. The separate seller preview continues to use demonstration data.

### Verification and reproduction

| Check | Final result |
| --- | --- |
| Frontend `npm test` | 104 passed across 14 Vitest files. Includes isolated mocked states, validation, confirmed writes, failure recovery and paginated fulfillment totals. |
| API-mode Chrome | 31 passed across nine specs. Seller and buyer journeys used authenticated FastAPI and disposable SQLite. The regression set also includes intercepted browser error and mobile-cart scenarios. |
| Demo-mode Chrome | 6 passed in a separate run with the API stopped. |
| Backend pytest | 116 passed, 22 guarded PostgreSQL tests skipped, one Starlette TestClient deprecation warning. |
| Frontend build and lint | `npm run lint` passed with zero warnings. `npm run build` passed with 94 modules. |
| Responsive and accessibility | Nine seller states fit 390, 768 and 1440 px. Desktop axe checks passed for all nine, with additional seller inventory checks at each width. Keyboard checks verified invalid-field focus, mobile menu Escape and focus return, and cancellation dialog initial focus, Escape and focus return. Fixed the add/edit document title and initial cancellation focus during browser verification. |
| Unexecuted | The approved PostgreSQL cluster was unavailable in this checkout. The guarded PostgreSQL browser specs `orders-integration.spec.js` and `seller-postgres.spec.js` remain outstanding. PostgreSQL locking, concurrent writes and transaction behavior need separate verification. |

1. From `backend`, set `PYTHON_DOTENV_DISABLED=1` and `DRYLEAF_FINAL_PG_TESTS=0`. Run `.venv/Scripts/python.exe -B -m pytest -q`. Start the guarded HTTP fixture with `.venv/Scripts/python.exe -B -m uvicorn tests.live_api:app --host 127.0.0.1 --port 8000`.
2. From `frontend`, run `npm test`, `npm run lint` and `npm run build`. For the API-mode frontend and browser runner, set `VITE_DATA_MODE=api`, `VITE_API_URL=http://127.0.0.1:8000`, `DRYLEAF_LIVE_API=http://127.0.0.1:8000`, `PLAYWRIGHT_CHANNEL=chrome` and `VITE_MARKETPLACE_CURRENCY=USD` for the USD-denominated fixtures. Use a fresh frontend server in this mode.
3. Run `npm run test:e2e -- e2e/seller-center.spec.js e2e/seller-integration.spec.js e2e/buyer-journey.spec.js e2e/marketplace.spec.js e2e/cart.spec.js e2e/auth-integration.spec.js e2e/storefront.spec.js e2e/login.spec.js e2e/register.spec.js --trace=off --output=test-results/stage04d`.
4. Stop the API and the API-mode frontend. In demo mode (`VITE_DATA_MODE=demo`), run `npm run test:e2e -- e2e/frontend-demo.spec.js --trace=off --output=test-results/stage04d-demo` with Chrome. Frontend-only demo tests require no account or database.

The [28 local seller screenshots](../../frontend/test-results/stage04d/seller-center-seller-publi-027ed-fills-a-real-customer-order-chromium) are Git-ignored. Filenames use `<screen>-<width>.png` for `onboarding`, `dashboard`, `products`, `filtered-products`, `add-product`, `edit-product`, `fulfillments`, `fulfillment-detail` and `cancel-dialog` at 390, 768 and 1440 px. The mobile menu is `seller-navigation-390.png`.

### Stage 04D file manifest

| Directory | Files |
| --- | --- |
| `frontend/src/layouts/` | `SellerLayout.jsx`, `seller-center.css` (new) |
| `frontend/src/pages/seller/` | `SellerDashboardPage.jsx`, `SellerDashboardPage.test.jsx`, `SellerProductsPage.jsx`, `SellerProductsPage.test.jsx`, `SellerProductFormPage.jsx` |
| `frontend/src/features/seller/components/` | `SellerOverview.jsx` (new), `SellerProductForm.jsx` |
| `frontend/src/features/orders/` | `OrdersPage.jsx`, `OrderDetailsPage.jsx` (shared buyer/seller pages) |
| `frontend/src/app/` | `App.test.jsx` |
| `frontend/e2e/` | `seller-center.spec.js` (new), `seller-integration.spec.js`, `orders-integration.spec.js` |
| `docs/integration/` | `MARKETPLACE_UX_PLAN.md` |

**Next action.** Integration lead to review the 16-file working tree. Member 01 reviews listing ownership, inventory and editing. Member 02 reviews buyer-facing catalogue regression. Member 03 reviews cart edits and checkout replay with later cart additions. Member 04 reviews shared order tracking, transitions, cancellation and the seller payment-status contract gap. After explicit Stage 04E approval and positive identification of the guarded PostgreSQL target, rerun its backend and browser suites and verify concurrent checkout, idempotency, stock restoration and buyer/seller isolation across the four modules.

## Stage 04E verification checkpoint

Implementation baseline: `06559eab9ec2d012600f2e76592395b320cf062a` (`feat(ux): enhance seller onboarding and fulfillment workspace`). The Stage 04E verification documentation checkpoint is `c42f8545861dbd2e506391973689147701e12287` (`docs(integration): record Stage 04E verification checkpoint`), whose parent is that implementation commit. The branch remained `feature/sprint2-marketplace-ux`; no push or merge was performed.

### Executed verification

| Check | Actual result |
| --- | --- |
| Git diff check | Passed before the Stage 04D checkpoint; the working tree was clean immediately after the commit. |
| Frontend Vitest | 104 of 104 passed across 14 files. |
| ESLint | Passed with zero warnings. |
| Production build | Passed; 94 modules transformed. |
| Backend pytest | 116 passed and 22 guarded PostgreSQL tests skipped; 2 warnings were reported. The guarded tests used `DRYLEAF_FINAL_PG_TESTS=0`. |
| API-mode Chrome | 31 of 31 passed against the disposable SQLite FastAPI fixture. |
| Demo-mode Chrome | 6 of 6 passed with `VITE_DATA_MODE=demo` and `PLAYWRIGHT_CHANNEL=chrome`. |
| Prettier check | Not clean across 56 existing frontend files. This report is a baseline formatting issue; no unrelated formatting rewrite was performed. |

The API-mode run verified public, buyer and seller interface journeys, including the seller-center browser scenario and the buyer checkout recovery journey. Those browser runs used disposable SQLite and explicitly intercepted only the documented mobile-cart scenario. They do not establish PostgreSQL transaction or concurrency verification.

### PostgreSQL blocker

The pinned port `127.0.0.1:55433` was not listening in this workspace, and the approved cluster root at `E:\Sprint_2\DryLeaf-Seller\backend\.venv\dryleaf-final-integration-pg17` was unavailable as a live target. The guarded PostgreSQL tests remain unexecuted; no fallback database or credentials were used.

Required transfer step: stop the ordinary PostgreSQL service if needed, transfer the reviewed commit without rewriting history, run `postgres_fullstack.py --mode pytest` and `--mode browser` on the original integration machine with the pinned system identifier and credentials, and only then update this section with the actual run counts and database confirmation.

### Remaining limitations

- PostgreSQL concurrency, idempotency replay, rollback and stock restoration remain unverified in this checkout.
- Prettier reports baseline formatting differences outside the reviewed Stage 04D scope.
- Seller fulfillment responses omit payment status; the existing UI limitation remains documented and no contract was added.

## Stage 04E.2 Docker PostgreSQL verification

Stage 04E.2 is complete for the approved local Docker target. The earlier Stage 04E checkpoint's unavailable-native-PostgreSQL blocker is historical and is superseded by this isolated Docker environment; the native PostgreSQL guard and default behavior remain intact.

- PostgreSQL 17.11 is pinned to image digest `sha256:996e9dc583ba9f0265a2c75547a9c95fb22c251e394749cab205a0a00e1856a1`, loopback endpoint `127.0.0.1:55433`, system identifier `7717951785901502502`, and named volume `dryleaf-marketplace-postgres-data`.
- Integration tests and local development use separate databases and roles. Public database connections were revoked; integration roles cannot connect to the development database.
- The backend suite passed 148 tests, the real PostgreSQL Chrome suite passed 35 scenarios, and the frontend suite passed 104 tests. ESLint, production build, and targeted Prettier checks passed.
- Persistence checks retained synthetic development accounts/listing through browser refresh, frontend/backend restarts, and Compose stop/start. The system identifier and volume remained unchanged.
- The inaccessible `.pytest_cache/` warning was resolved without changing directory contents or ACLs: the cache is Git-ignored, has no tracked files, and PostgreSQL test runs disable pytest's cache provider.
- Full Prettier still reports 55 untouched baseline frontend files. Cross-member reviews remain outstanding; no approval is implied.
- The integration operator subsequently confirmed that the complete website started successfully and the manual acceptance checklist was satisfactory. This is operator-reported acceptance, not an automated test rerun in Stage 05A.

See the [Docker PostgreSQL setup and verification record](./DOCKER_POSTGRES_SETUP.md), [Sprint 2 integration status](./SPRINT_2_INTEGRATION_STATUS.md#stage-04e2-docker-postgresql-addendum), and [operator startup commands](../../ORDER_INTEGRATION.md#docker-postgresql-development-and-integration-target). No push or merge was performed.
