# DryLeaf Sprint 2 - Member 02

## 1. Assignment

Module:
Buyer Marketplace and Catalogue Integration

Responsibility:
Full-stack feature development

Assigned branch:
feature/sprint2-buyer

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
- MARKETPLACE.md
- frontend/API_CONTRACTS.md

Use accepted architecture decisions.

Some existing documentation describes older
implementations and may be outdated.

Verify documentation against actual source code.

Avoid repeatedly loading unrelated project files.

## 3. Objective

Implement a functional buyer marketplace
connected to the actual FastAPI backend.

Buyers must be able to discover products
created by sellers, search and filter listings,
view accurate product details and proceed
to the shopping cart workflow.

Preserve the existing marketplace design.

## 4. Existing Implementation

The reviewed baseline contains:

- Buyer registration and login.
- JWT authentication.
- Buyer dashboard.
- Product catalogue interface.
- Product details interface.
- Search and filtering components.
- Product listing API.
- Product details API.
- Backend sorting and pagination.
- Demonstration catalogue services.
- Product quantity selection interface.

Preserve existing working functionality.

Do not rebuild the marketplace from scratch.

## 5. Known Integration Problem

The existing frontend expects fields such as:

- variants
- price_minor
- currency
- destinations
- approval information

The actual backend uses a simpler product
model containing fields such as:

- id
- seller_id
- name
- description
- category
- pack_size
- price
- stock_quantity
- image_url

The frontend and backend data structures
are not fully aligned.

Resolve this issue using the existing
backend product model as the canonical source.

Do not introduce duplicate product models.

Do not create unsupported product variants.

Do not invent unavailable product information.

## 6. Backend Tasks

### Task 01 - Inspect Existing Product APIs

Review:

- backend/app/routers/products.py
- backend/app/schemas/product.py
- backend/app/models/product.py
- backend/app/core/dependencies.py

Verify:

- Existing request parameters.
- Existing response schemas.
- Buyer authentication requirements.
- Product filtering behavior.
- Product sorting behavior.
- Pagination behavior.
- Seller information exposure.

Report any conflicting contracts.

Coordinate product model changes with Member 01.

### Task 02 - Product Catalogue API

Existing endpoint:

GET /products

Preserve and improve the existing implementation.

Supported query parameters:

- page
- page_size
- search
- category
- seller_id
- min_price
- max_price
- in_stock
- sort

Requirements:

- Require authenticated buyer access.
- Retrieve actual database records.
- Validate query parameters.
- Apply filters before pagination.
- Return accurate product counts.
- Return consistent response structures.
- Exclude inactive products after the
  availability migration is integrated.

Do not make catalogue APIs public without
explicit team approval.

### Task 03 - Product Search

Support searching through existing
product information.

Search requirements:

- Product name.
- Product description.
- Case-insensitive matching.
- Valid search input length.
- Safe query handling.
- Meaningful empty results.

Reuse the existing SQLAlchemy implementation.

Do not add external search infrastructure.

### Task 04 - Product Filtering

Support agreed filters:

- Category.
- Seller.
- Minimum price.
- Maximum price.
- Stock availability.

Requirements:

- Validate price ranges.
- Reject invalid query values.
- Combine compatible filters.
- Preserve pagination behavior.
- Return only eligible product records.

Do not introduce unsupported destination
or certification filtering.

### Task 05 - Product Sorting

Preserve supported sort values:

- newest
- price_asc
- price_desc
- name_asc
- name_desc

Requirements:

- Apply sorting before pagination.
- Use deterministic ordering.
- Reject unsupported sorting values.
- Ensure displayed order matches API results.

### Task 06 - Product Details API

Existing endpoint:

GET /products/{product_id}

Return actual product information.

Include supported fields:

- Product ID.
- Product name.
- Description.
- Category.
- Pack size.
- Price.
- Available stock.
- Image URL.
- Seller information.
- Availability status when implemented.

Return HTTP 404 for missing products.

Inactive product handling must follow
the agreed API contract.

Do not expose seller credentials or
unnecessary private information.

## 7. Frontend Tasks

### Task 07 - Catalogue API Adapter

Review:

- frontend/src/features/catalogue/api.js
- frontend/src/features/catalogue/apiService.js
- frontend/src/config/dataMode.js
- frontend/src/api/client.js

Implement a consistent mapping between
the actual backend responses and the
existing frontend components.

Requirements:

- Use the existing authenticated API client.
- Map actual backend product fields correctly.
- Handle decimal price values consistently.
- Preserve product identifiers.
- Display actual stock quantities.
- Handle nullable image URLs.
- Support agreed pagination responses.

Do not fabricate variant data, currency,
destination eligibility or approval status.

Use the accepted marketplace currency
configuration after team approval.

Do not silently convert existing prices.

### Task 08 - Live Product Catalogue

Review:

frontend/src/pages/buyer/CataloguePage.jsx

Connect the catalogue page to the actual API.

Display:

- Product name.
- Product image or placeholder.
- Category.
- Pack size.
- Product price.
- Stock availability.
- Seller information if available.

Requirements:

- Actual seller-created products must appear.
- Display loading states.
- Display empty results.
- Display meaningful backend errors.
- Provide retry functionality.
- Preserve responsive design.

Never silently fall back to mock data
when the live API fails.

### Task 09 - Product Card Component

Review:

frontend/src/features/catalogue/components/ProductCard.jsx

Adapt the existing component to display
the canonical product model.

Requirements:

- Display correct product price.
- Display correct pack size.
- Display available stock.
- Handle missing product images.
- Link to the correct product details page.
- Avoid unsupported product information.

Preserve the existing visual design.

### Task 10 - Search and Filter Interface

Review:

frontend/src/features/catalogue/components/CatalogueFilters.jsx

Connect supported filters to the real API.

Requirements:

- Product search.
- Category filter.
- Price range filter.
- Stock availability filter.
- Sorting controls.
- Clear filters functionality.
- Pagination controls.

Preserve URL-based filter state where practical.

Reset pagination when filter criteria change.

Avoid unnecessary repeated API requests.

Do not display unsupported filters as
functional controls.

### Task 11 - Product Details Page

Review:

frontend/src/pages/buyer/ProductDetailsPage.jsx

Integrate the actual product details API.

Display:

- Product name.
- Description.
- Product image.
- Category.
- Pack size.
- Price.
- Available stock.
- Seller name when supplied.
- Quantity selection.

Handle:

- Loading state.
- Product not found.
- Product unavailable.
- Backend errors.
- Missing optional fields.

Remove incompatible assumptions about
multiple product variants.

Reuse existing product detail components.

### Task 12 - Product Purchase Panel

Review:

frontend/src/features/catalogue/components/ProductPurchasePanel.jsx

Responsibilities:

- Adapt the panel to the canonical product model.
- Display correct product price.
- Display actual stock quantity.
- Display the existing pack size.
- Restrict quantity selection to available stock.
- Disable purchases when unavailable.

Member 03 owns actual Add to Cart integration.

Coordinate the component interface with Member 03.

Suggested integration values:

- product_id
- quantity
- stock_quantity
- is_active, when available

Do not implement duplicate cart logic.

The frontend must not be the only source
of stock validation.

### Task 13 - Buyer Navigation

Preserve existing routes:

- /buyer/dashboard
- /products
- /products/{product_id}

Ensure authenticated buyers can navigate
from their dashboard to the marketplace.

Ensure unauthorized catalogue requests
are handled appropriately.

Coordinate shared routing changes with
the integration lead.

Do not redesign authentication.

### Task 14 - Demo and Live Data Separation

The baseline frontend development mode
defaults to demonstration data.

Use:

VITE_DATA_MODE=api

for actual integration verification.

Requirements:

- Preserve explicitly labelled demo mode.
- Keep demo and live services separate.
- Do not substitute mock products after
  live API errors.
- Verify the final marketplace using
  actual database-backed product records.

### Task 15 - UI Improvements

Preserve existing Figma-inspired design.

Improve only where necessary:

- Mobile responsiveness.
- Product card consistency.
- Search and filter usability.
- Product detail layout.
- Loading indicators.
- Empty states.
- Error messages.
- Accessibility.

Do not introduce an unnecessary new UI framework.

## 8. File Ownership

Primary backend files:

- backend/app/routers/products.py
- backend/tests/test_products.py

Primary frontend files:

- frontend/src/features/catalogue/api.js
- frontend/src/features/catalogue/apiService.js
- frontend/src/features/catalogue/components/
- frontend/src/pages/buyer/CataloguePage.jsx
- frontend/src/pages/buyer/ProductDetailsPage.jsx
- Catalogue-related frontend tests

Coordinate shared schema changes with Member 01.

Do not independently modify the product model.

Do not create unnecessary duplicate components.

## 9. Shared Files

Coordinate before editing:

- backend/app/models/product.py
- backend/app/schemas/product.py
- frontend/src/app/App.jsx
- frontend/src/pages/DashboardPage.jsx
- frontend/src/layouts/BuyerLayout.jsx
- frontend/src/api/client.js
- frontend/src/config/dataMode.js
- Shared CSS files.
- Authentication modules.
- Shared navigation components.

ProductPurchasePanel.jsx is a coordinated
integration boundary between Members 02 and 03.

Agree on its interface before parallel edits.

## 10. Integration Dependencies

### Member 01 - Seller Management

Consume actual seller-created product records.

Coordinate:

- Product response schema.
- Product availability field.
- Product price representation.
- Stock quantity.
- Image URL.
- Product ownership information.

Do not create separate marketplace product tables.

### Member 03 - Cart and Checkout

Provide the agreed product identifier
and selected quantity.

Coordinate Add to Cart integration.

Member 03 owns cart API calls and cart state.

The catalogue must not duplicate
shopping cart functionality.

### Member 04 - Order Management

Display actual available stock after
successful order creation or cancellation.

Refresh product information where required.

Do not implement inventory deduction
or order creation logic.

## 11. Backend Testing

Use existing Pytest infrastructure.

Test:

- Successful product listing.
- Product details retrieval.
- Product search.
- Category filtering.
- Price range filtering.
- Stock availability filtering.
- Seller filtering.
- Product sorting.
- Pagination.
- Invalid query parameters.
- Missing product handling.
- Inactive product filtering after integration.
- Unauthorized requests.
- Seller attempting buyer-only API access.
- Correct public seller information.

Use isolated test data.

Do not modify production records.

## 12. Frontend Testing

Use existing Vitest and Playwright tooling.

Test:

- Live catalogue rendering.
- Product card field mapping.
- Actual price display.
- Product search.
- Product filtering.
- Product sorting.
- Pagination.
- Product details navigation.
- Quantity selection.
- Out-of-stock handling.
- Loading states.
- Empty states.
- Backend error handling.
- Missing product images.
- Responsive layouts.
- Authentication requirements.

Verify that live API failures never
silently display demonstration data.

## 13. Implementation Priority

P0 - Mandatory:

- Inspect existing frontend and backend.
- Resolve product data contract mismatch.
- Integrate actual catalogue API.
- Integrate actual product details API.
- Display correct price and stock.
- Preserve authentication.
- Provide the cart integration interface.
- Run relevant tests.

P1 - Important:

- Complete search and filtering integration.
- Improve sorting and pagination.
- Improve responsive design.
- Handle inactive products.
- Improve loading and error states.
- Expand automated integration tests.

Do not sacrifice security or data integrity.

Document incomplete functionality.

## 14. Acceptance Criteria

The module is accepted when:

1. A seller creates an actual product.
2. A buyer logs into the platform.
3. Buyer opens the live marketplace.
4. The seller-created product appears.
5. Product price matches the database value.
6. Product stock matches the database value.
7. Buyer can search for the product.
8. Buyer can apply supported filters.
9. Buyer can open product details.
10. Buyer can select a valid quantity.
11. The product ID and quantity are
    compatible with the cart module.
12. Unavailable products cannot be purchased.
13. Unauthorized access is rejected.
14. Existing authentication remains functional.
15. Relevant tests are executed.

The final demonstration must use actual APIs
and isolated database-backed test records.

Do not claim incomplete criteria are achieved.

## 15. Out of Scope

Do not implement:

- Seller product management forms.
- Product ownership transfer.
- Shopping cart backend.
- Checkout functionality.
- Order creation.
- Inventory deduction.
- Payment gateway integration.
- AI forecasting engine.
- AI recommendations.
- Administrator dashboard.
- Authentication redesign.

Preserve existing demonstration components.

## 16. Suggested Commit Milestones

Use actual completed work to determine commits.

Examples:

fix(catalogue): align product response contract

feat(catalogue): integrate live product listing

feat(catalogue): connect product details API

fix(catalogue): display actual price and stock

feat(catalogue): integrate search and filters

feat(catalogue): implement sorting and pagination

fix(buyer-ui): improve product availability states

test(catalogue): verify live marketplace integration

docs(catalogue): document integration requirements

Do not fabricate commits or contributions.

Use the actual contributor's Git identity.

## 17. Pull Request Requirements

Target branch:

develop/sprint-2

Include:

- Implemented feature summary.
- API contract changes.
- Changed files.
- Frontend screenshots.
- Actual backend test results.
- Actual frontend test results.
- Integration requirements.
- Known limitations.

Request review from another team member.

Do not merge directly into main.

## 18. Agent Execution Rules

Before coding:

- Verify the assigned branch.
- Read relevant project instructions.
- Inspect the existing source code.
- Identify incompatible data contracts.
- Identify shared file dependencies.
- Provide a concise implementation plan.

During implementation:

- Work within the assigned module.
- Preserve existing architecture.
- Reuse existing UI components.
- Avoid unnecessary dependencies.
- Coordinate shared file changes.
- Keep demo data separate.
- Keep context usage efficient.

After implementation:

- Review git diff.
- Execute relevant tests.
- Verify the actual API integration.
- Document remaining limitations.
- Suggest meaningful commits.
- Obtain member approval before push or merge.

## 19. Required Final Report

Report:

- Completed tasks.
- Incomplete tasks.
- Changed files.
- API integration changes.
- Product data mapping changes.
- Actual backend test results.
- Actual frontend test results.
- Cart integration requirements.
- Known limitations.
- Suggested commit messages.

Never claim functionality is complete
without supporting implementation evidence.

## 20. Buyer integration handoff

The live catalogue uses the existing buyer JWT session for `GET /products` and
`GET /products/{product_id}`. The public, variant-based examples in
`frontend/API_CONTRACTS.md` apply to the demo. Both live endpoints now select
active products. Counts and pagination use the same filters. A missing or
inactive detail returns 404. Active products with zero stock remain discoverable.

List items retain their integer ID, seller ID, decimal price, pack size and
stock quantity. The detail adds the seller's public ID and name. The adapter
maps the optional image URL for the gallery and derives the page count from
`total` and `page_size`. Search, category, seller ID, decimal price bounds,
three stock choices and five sort orders use the existing query contract.
The API has no category or seller facet endpoint. The filter form therefore
accepts a category name and seller ID.

### Run against an isolated PostgreSQL database

1. With Member 01's product model present, configure `DB_HOST`, `DB_PORT`,
   `DB_NAME`, `DB_USER`, `DB_PASSWORD` and `JWT_SECRET_KEY` for the isolated
   backend. Keep credentials outside version control. Provision the existing
   users table on a fresh database, then apply
   `backend/migrations/001_create_products_and_cart_items.sql` and
   `002_add_product_availability.sql` once, in order. A database already at
   migration 002 is ready. Member 02 adds no migration, model or route registration.
2. From `backend`, run `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`.
   From `frontend`, set `VITE_DATA_MODE=api` and
   `VITE_API_URL=http://127.0.0.1:8000`, then run `npm run dev`.
   The default CORS settings include `http://127.0.0.1:5173`.
   Set `CORS_ORIGINS` to the frontend origin when using another origin.
3. For a database whose prices are confirmed to be USD, set
   `VITE_MARKETPLACE_CURRENCY=USD` before starting Vite or building.
   With the setting absent, the catalogue displays the stored decimal amount
   and identifies the unconfirmed currency. Both configurations preserve the amount.
4. Create an active product using a seller account. Log in as a buyer and open
   **Browse the pantry** from the dashboard. Search the product, open its details
   and compare its pack size, price and stock with the seller record.
5. To repeat the browser checks, set `DRYLEAF_LIVE_API` to the same isolated
   API origin as `VITE_API_URL` in the frontend shell and run
   `npm run test:e2e -- e2e/marketplace.spec.js` in API mode.
   These checks create test accounts and products. For demo regression checks,
   restart Vite in demo mode and run `npm run test:e2e -- e2e/frontend-demo.spec.js`.
   For the unit suites run `python -m pytest -q` from `backend` and
   `npm test` from `frontend`.

### Cart and order dependencies

Member 03 can pass `onAddToCart({ product_id, quantity })` and `cartPending`
through `ProductDetailsPage` to `ProductPurchasePanel`. The button enables for
an active, stocked live product once the callback is connected. Member 03 owns
the authenticated `POST /buyer/cart/items`, pending state, success/error feedback
and backend availability and stock revalidation. The panel sends only ID and
quantity. It performs no inventory mutation.

The catalogue reads stock again when reopened. With Member 04's order module
integrated, verify stock after order creation and an allowed cancellation.
The integration lead should review the buyer guard in `App.jsx` and live/demo
labels in `BuyerLayout.jsx` when assembling `develop/sprint-2`.

### Verification on 2026-12-10

| Check | Result |
| --- | --- |
| Full backend Pytest suite | 92 passed, one Starlette TestClient deprecation warning |
| Full frontend Vitest suite | 59 passed |
| Live catalogue Playwright suite | 3 passed on a fresh PostgreSQL 17.6 database with migrations 001 and 002. The same 3 passed on the temporary SQLite API. |
| Existing demo Playwright suite | 6 passed |
| Frontend lint and production build | Passed |

The PostgreSQL browser run registered real test accounts, created two products
through the seller API, signed in through the buyer UI, and verified discovery,
filters, pagination, bounded quantity, seller deactivation and access control.
A direct database read confirmed both products' prices, stock, pack sizes and
activation states. Browser screenshots cover 390, 768 and 1440 pixels.
Cart callback tests used an isolated handler. Cart submission, checkout and
order tracking await cross-module integration.
