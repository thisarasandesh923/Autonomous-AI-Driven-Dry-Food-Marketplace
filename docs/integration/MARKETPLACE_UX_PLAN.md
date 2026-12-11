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
