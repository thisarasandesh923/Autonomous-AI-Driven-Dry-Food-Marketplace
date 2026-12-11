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
