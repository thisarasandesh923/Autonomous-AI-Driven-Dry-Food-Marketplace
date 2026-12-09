# DryLeaf Sprint 2 - Member 01

## 1. Assignment

Module:
Seller and Product Management

Responsibility:
Full-stack feature development

Assigned branch:
feature/sprint2-seller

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
- SELLER_INTEGRATION.md

Use accepted architecture decisions.

Do not repeatedly load unrelated documentation
or source files.

Inspect the actual implementation before editing.

## 3. Objective

Implement a functional seller product management
module using the existing frontend, backend
and PostgreSQL database.

A seller must be able to create, retrieve,
update and manage their own products.

Products must be available to the buyer
marketplace through the agreed API contract.

## 4. Existing Implementation

The reviewed baseline contains:

- Seller registration and login.
- JWT authentication.
- Seller role validation.
- Seller dashboard API.
- Seller dashboard frontend.
- Product database model.
- Product creation API.
- Seller-specific inventory retrieval.

Preserve and extend these features.

Do not rebuild existing authentication
or create duplicate product models.

## 5. Backend Tasks

### Task 01 - Inspect Existing Product Model

Review:

- backend/app/models/product.py
- backend/app/schemas/product.py
- backend/app/routers/seller.py

Verify current field types, constraints,
validation rules and ownership handling.

Report any conflicting documentation.

### Task 02 - Product Availability Migration

Stage 03 migration (apply after 001):

backend/migrations/002_add_product_availability.sql

Adds the following field to the existing products table:

is_active BOOLEAN NOT NULL DEFAULT TRUE

Product responses expose the persisted boolean. The create request
does not accept it, and the seller availability write endpoint remains
out of scope for Stage 03.

Requirements:

- Verify the migration number is available.
- Preserve all existing product records.
- Preserve existing product IDs.
- Update the SQLAlchemy model.
- Update relevant Pydantic schemas.
- Validate existing records before adding constraints.
- Never modify historical migrations.
- Test against an isolated PostgreSQL database.

Coordinate this change with Members 02, 03 and 04.

### Task 03 - Product Creation API

Existing endpoint:

POST /seller/products

Reuse the existing implementation.

Verify:

- Seller authentication.
- Seller role authorization.
- Product name validation.
- Description validation.
- Category validation.
- Pack size validation.
- Required origin: trimmed, non-empty text, maximum 100 characters.
- Positive product price.
- Non-negative stock quantity.
- Optional image URL validation.

The existing create schema also accepts nullable ingredients, allergens,
packaging, shelf life, and storage instructions.

The seller_id must be obtained from the
authenticated account.

Never trust a client-provided seller_id.

Preserve existing response compatibility.

### Task 04 - Seller Product Retrieval API

Implement if not already available:

GET /seller/products

Requirements:

- Return only authenticated seller's products.
- Include active and inactive owned products.
- Return accurate prices and stock quantities.
- Follow the agreed response schema.
- Handle sellers with no products.
- Prevent cross-seller data access.

### Task 05 - Product Update API

Implement:

PATCH /seller/products/{product_id}

Allow updates to approved product fields:

- name
- description
- category
- pack_size
- price
- stock_quantity
- image_url

Requirements:

- Enforce seller ownership.
- Validate every updated field.
- Reject unauthorized access.
- Reject invalid prices.
- Reject negative stock quantities.
- Preserve product ID and seller ownership.
- Coordinate stock changes with order transactions.
- Use compatible database row locking.
- Coordinate the stock-write contract before implementation: a lock
  alone cannot prevent a stale absolute quantity from overwriting an
  order deduction or cancellation restoration.
- Return the updated product.

Do not allow product ownership transfer.

### Task 06 - Product Availability API

Implement:

PATCH /seller/products/{product_id}/availability

Request:

{
  "is_active": false
}

Requirements:

- Enforce product ownership.
- Support activation and deactivation.
- Preserve product history.
- Do not physically delete products.
- Return the updated product.

Coordinate inactive-product filtering
with Member 02.

Coordinate inactive-product cart and checkout
validation with Members 03 and 04.

### Task 07 - Seller Dashboard Improvements

Preserve:

GET /seller/dashboard

Display actual database-backed information:

- Total owned products.
- Available stock.
- Product inventory.
- Product availability.

Only add metrics supported by actual data.

Do not fabricate:

- Revenue.
- Orders.
- Sales growth.
- Approval status.
- AI demand forecasts.

Order-related dashboard integration requires
coordination with Member 04.

## 6. Frontend Tasks

Preserve the existing marketplace visual design.

Reuse existing UI components, layout,
API client and authentication context.

### Task 08 - Seller Product API Service

Extend the existing seller API service.

Support:

- Create product.
- Retrieve seller products.
- Update product.
- Update availability.

Use the existing authenticated API client.

Handle loading, errors and authorization failures.

Do not silently substitute mock data.

### Task 09 - My Products Page

Proposed file:

frontend/src/pages/seller/SellerProductsPage.jsx

Create a responsive product management page.

Display:

- Product image or placeholder.
- Product name.
- Category.
- Pack size.
- Price.
- Available stock.
- Availability status.
- Edit action.
- Activate or deactivate action.

Include:

- Add Product button.
- Loading state.
- Empty state.
- Error state.
- Appropriate confirmation messages.

Use actual seller-owned product records.

### Task 10 - Add Product Form

Create a reusable product form.

Suggested location:

frontend/src/features/seller/components/

Form fields:

- Product name.
- Description.
- Category.
- Pack size.
- Price.
- Stock quantity.
- Origin (required).
- Image URL, if supported.

Requirements:

- Validate required fields.
- Validate positive prices.
- Validate non-negative integer stock.
- Display backend validation errors.
- Prevent duplicate submissions.
- Display successful creation feedback.
- Refresh the actual product list after success.

Do not add an image upload service unless
explicitly approved by the team.

### Task 11 - Edit Product Form

Reuse the product form where practical.

Requirements:

- Load existing product details.
- Allow approved fields to be edited.
- Submit changes to the update API.
- Display validation errors.
- Refresh the actual product list.
- Preserve existing product information
  when an update fails.

### Task 12 - Availability Controls

Allow sellers to activate or deactivate
their own products.

Requirements:

- Display the current availability state.
- Request confirmation where appropriate.
- Send changes through the real API.
- Refresh the displayed product status.
- Handle failed requests correctly.

Never remove historical product data.

### Task 13 - Seller Navigation

Proposed routes:

- /seller/products
- /seller/products/new
- /seller/products/{product_id}/edit

These routes must be registered through
the existing application routing architecture.

Coordinate frontend/src/app/App.jsx
with the integration lead.

Preserve the existing seller dashboard route.

## 7. File Ownership

Primary backend files:

- backend/app/models/product.py
- backend/app/schemas/product.py
- backend/app/routers/seller.py
- Assigned product availability migration
- Seller-related backend test files

Primary frontend files:

- frontend/src/features/seller/
- frontend/src/pages/seller/
- Seller-specific components and tests

Proposed new files must follow the existing
project directory conventions.

Do not create unnecessary duplicate services
or components.

## 8. Shared Files

Coordinate before editing:

- frontend/src/app/App.jsx
- frontend/src/layouts/SellerLayout.jsx
- backend/app/main.py
- backend/app/models/__init__.py
- Shared API client.
- Shared CSS and UI components.
- Shared navigation.
- Database configuration.

Member 04 may also require seller navigation
and order-related dashboard changes.

Agree on file ownership before editing.

Do not overwrite another member's changes.

## 9. Integration Dependencies

### Member 02 - Buyer Marketplace

Use the flat ProductRead contract, including required origin. Product
details add seller summary data. Preserve buyer-only JWT access. Once
availability is implemented, exclude inactive products from discovery
and treat active zero-stock products separately from inactive ones.
Coordinate the visibility and stock-filter behavior with Member 02.

### Member 03 - Cart and Checkout

Provide accurate:

- Product ID.
- Product price.
- Stock quantity.
- Availability state.

Cart validation must use actual product records.

Coordinate how an existing cart line behaves after deactivation or a
price or stock change. Cart does not reserve inventory. Revalidate
availability, server-side price and stock at checkout; do not trust a
stale cart amount or quantity. Coordinate a common product locking order
and transaction boundary for checkout and seller inventory writes.

### Member 04 - Order Management

Coordinate:

- Product inventory locking.
- Stock deduction.
- Cancellation stock restoration.
- Historical product preservation.

Deduct stock during successful order creation and restore it exactly
once on valid cancellation, using compatible transactional stock
writes. Preserve historical order snapshots and product references
when products are edited or deactivated; do not hard-delete products.

Do not implement duplicate order logic.

## 10. Backend Testing

Extend the existing Pytest suites.

Test:

- Successful product creation.
- Invalid product name.
- Invalid product price.
- Negative stock quantity.
- Seller product retrieval.
- Successful product update.
- Seller product activation.
- Seller product deactivation.
- Unauthenticated requests.
- Buyer attempting seller operations.
- Cross-seller product access.
- Cross-seller product modification.
- Preservation of existing records.
- Product availability migration.

Execute relevant PostgreSQL tests for
migration and transaction behavior.

Do not use production databases.

## 11. Frontend Testing

Use existing Vitest and Playwright tooling.

Test:

- My Products page rendering.
- Empty product list.
- Add Product form validation.
- Successful product creation.
- Edit Product functionality.
- Availability controls.
- Loading states.
- Backend errors.
- Unauthorized access handling.
- Mobile responsive behavior.

Use isolated test data.

## 12. Implementation Priority

P0 - Mandatory:

- Inspect existing implementation.
- Preserve existing authentication.
- Verify product creation API.
- Implement seller product retrieval.
- Implement Add Product interface.
- Display actual owned products.
- Verify seller ownership.
- Run relevant tests.

P1 - Important:

- Product editing.
- Product availability migration.
- Activate and deactivate controls.
- Inventory management improvements.
- Responsive UI improvements.
- Additional integration tests.

Do not skip security or data integrity
requirements to complete features faster.

Document incomplete P1 functionality.

## 13. Acceptance Criteria

The module is accepted when:

1. A seller logs into the existing system.
2. Seller opens the My Products page.
3. Seller creates a valid product.
4. Product persists in PostgreSQL.
5. Product appears in the seller product list.
6. Seller can update owned product information.
7. Invalid prices and quantities are rejected.
8. Unauthorized product updates are rejected.
9. Product availability can be managed.
10. Active products are compatible with
    the buyer catalogue API.
11. Existing authentication remains functional.
12. Relevant automated tests are executed.

Any incomplete criteria must be documented.

## 14. Out of Scope

Do not implement:

- Buyer catalogue redesign.
- Shopping cart functionality.
- Checkout functionality.
- Order creation.
- Order tracking.
- Payment gateway integration.
- AI forecasting engine.
- Administrator dashboard.
- Authentication redesign.

Preserve existing AI prototype components.

## 15. Suggested Commit Milestones

Use actual completed work to determine commits.

Examples:

feat(seller): add product availability migration

feat(seller): implement owned product retrieval

feat(seller): implement product update API

feat(seller): add product availability controls

feat(seller-ui): add product management page

feat(seller-ui): integrate product creation form

feat(seller-ui): integrate product editing

test(seller): verify validation and ownership

docs(seller): document module integration

Do not fabricate commits or contributions.

Use the actual contributor's Git identity.

## 16. Pull Request Requirements

Target branch:

develop/sprint-2

Include:

- Implemented feature summary.
- Changed files.
- Database migration information.
- API changes.
- Frontend screenshots.
- Actual test results.
- Known limitations.
- Required integration changes.

Request review from another team member.

Do not merge directly into main.

## 17. Agent Execution Rules

Before coding:

- Verify the assigned branch.
- Read relevant project instructions.
- Inspect the existing source code.
- Identify conflicting contracts.
- Provide a concise implementation plan.

During implementation:

- Work within this module's scope.
- Preserve existing functionality.
- Reuse existing architecture.
- Avoid unnecessary dependencies.
- Coordinate shared file changes.
- Keep token usage efficient.

After implementation:

- Review git diff.
- Execute relevant tests.
- Report actual results.
- Document remaining limitations.
- Suggest meaningful commits.
- Obtain member approval before push or merge.

## 18. Required Final Report

Report:

- Completed tasks.
- Incomplete tasks.
- Changed files.
- API endpoints implemented.
- Database changes.
- Actual backend test results.
- Actual frontend test results.
- Integration requirements.
- Known limitations.
- Suggested commit messages.

Never claim functionality is complete
without supporting implementation evidence.
