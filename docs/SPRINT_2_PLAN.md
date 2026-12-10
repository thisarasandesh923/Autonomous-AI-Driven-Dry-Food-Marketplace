# DryLeaf - Sprint 2 Development Plan

## 1. Sprint Information

Project:
DryLeaf - Autonomous AI-Driven Dry Food Marketplace

Institution:
Faculty of Engineering, University of Ruhuna

Team Size:
4 Members

Development Phase:
Sprint 2

Evaluation Date:
2026-12-11

Stable Branch:
main

Integration Branch:
develop/sprint-2

## 2. Sprint Objective

Develop a functional end-to-end marketplace MVP
based on the client's initial project feedback.

Prioritize business workflow improvements,
frontend-backend integration, database consistency,
security, testing and individual contributions.

Avoid unnecessary architectural changes and
preserve the existing implementation.

## 3. Required Project Context

Before implementation, read:

- AGENTS.md
- docs/PROJECT_CONTEXT.md
- docs/BUSINESS_WORKFLOW.md
- docs/API_CONTRACTS.md
- docs/DATABASE_SCHEMA.md

Each member must also read their assigned
individual task documentation.

Actual source code must be inspected before
implementing changes.

## 4. Sprint Scope

The target marketplace workflow is:

Seller Registration and Login
-> Seller Product Management
-> Buyer Product Discovery
-> Shopping Cart
-> Checkout
-> Order Creation
-> Seller Order Processing
-> Buyer Order Tracking

All modules must use compatible API contracts
and the existing PostgreSQL architecture.

## 5. Development Priorities

### P0 - Mandatory MVP Features

- Preserve existing authentication.
- Seller product creation interface.
- Seller-owned product retrieval.
- Live buyer catalogue integration.
- Live product details integration.
- Functional Add to Cart operation.
- Shopping cart retrieval and display.
- Basic checkout interface.
- Persistent order creation.
- Correct stock deduction.
- Seller-specific order retrieval.
- Basic buyer order history.
- Role and ownership validation.

### P1 - Important Enhancements

- Seller product editing.
- Product availability management.
- Cart quantity updates.
- Cart item removal.
- Improved catalogue search and filtering.
- Seller fulfillment status updates.
- Buyer order status tracking.
- Multi-vendor fulfillment handling.
- Safe cancellation and inventory restoration.
- Duplicate order prevention.
- Responsive interface improvements.
- Automated integration testing.
- Loading, empty and error states.

Security, transaction integrity and duplicate
order protection are mandatory wherever the
related functionality is implemented.

### P2 - Future Development

- Live payment gateway integration.
- External delivery provider integration.
- Full administrator dashboard.
- Automated vendor verification.
- Product quality compliance automation.
- Functional AI demand forecasting engine.
- AI recommendation engine.
- Advanced seller analytics.
- Customer reviews and ratings.
- Two-factor authentication.

Do not prioritize P2 features over an incomplete
core marketplace workflow.

## 6. Team Responsibilities

### Member 01 - Seller and Product Management

Branch:
feature/sprint2-seller

Task Documentation:
docs/tasks/MEMBER_01.md

Responsibilities:

- Seller product management.
- Product creation interface.
- Product editing.
- Inventory management.
- Product availability controls.
- Seller dashboard improvements.
- Seller product API improvements.
- Product ownership validation.
- Product-related database migration.
- Relevant frontend and backend tests.

Deliverable:

A seller can create and manage owned products
using the actual backend and database.

### Member 02 - Buyer Marketplace

Branch:
feature/sprint2-buyer

Task Documentation:
docs/tasks/MEMBER_02.md

Responsibilities:

- Catalogue frontend-backend integration.
- Product API contract alignment.
- Product details integration.
- Product search and filtering.
- Product sorting and pagination.
- Price and stock display.
- Responsive marketplace interface.
- Loading, empty and error states.
- Removal of mock-data dependency from
  the actual marketplace workflow.
- Relevant frontend and backend tests.

Deliverable:

A buyer can discover actual products created
by sellers and view accurate product information.

### Member 03 - Shopping Cart and Checkout

Branch:
feature/sprint2-cart

Task Documentation:
docs/tasks/MEMBER_03.md

Responsibilities:

- Existing cart API integration.
- Add to Cart functionality.
- Shopping cart page.
- Cart quantity updates.
- Cart item removal.
- Server-calculated cart totals.
- Stock validation.
- Checkout interface.
- Delivery information validation.
- Order creation API consumption.
- Relevant frontend and backend tests.

Deliverable:

A buyer can manage a shopping cart and submit
a valid checkout request to the order module.

### Member 04 - Order Management and Tracking

Branch:
feature/sprint2-orders

Task Documentation:
docs/tasks/MEMBER_04.md

Responsibilities:

- Order database models.
- Order-related database migrations.
- Transactional order creation.
- Seller-specific fulfillment grouping.
- Purchase-time price snapshots.
- Inventory deduction.
- Duplicate order prevention.
- Buyer order history.
- Seller order management.
- Fulfillment status updates.
- Order tracking.
- Safe cancellation and stock restoration.
- Relevant frontend and backend tests.

Deliverable:

A buyer can create and track persistent orders.
Sellers can manage their own fulfillments.

## 7. Shared Architecture Decisions

The following principles apply to all modules:

- Preserve React.js and FastAPI.
- Preserve PostgreSQL and SQLAlchemy.
- Preserve existing JWT authentication.
- Use the existing product model as the
  canonical product data source.
- Keep demo services separate from live APIs.
- Use one shared checkout endpoint.
- Use server-side price calculations.
- Deduct stock during successful order creation.
- Preserve historical purchase information.
- Enforce buyer and seller ownership.

The team must finalize:

- MVP currency.
- Supported test or manual payment method.
- Aggregate order status rules.
- Final product response schema.
- Migration sequence.
- Shared application routing changes.

Record final decisions in the relevant
shared documentation before implementation.

## 8. Implementation Sequence

### Phase 1 - Common Foundation

All members must agree on:

- Shared project documentation.
- API contracts.
- Database schema.
- Business workflow.
- Module boundaries.
- File ownership.
- Migration sequence.
- Currency and payment configuration.

Complete this phase before creating
individual development branches.

### Phase 2 - Parallel Development

Members work independently on their
assigned feature branches.

Member 01 develops seller functionality.

Member 02 develops catalogue functionality.

Member 03 develops cart and checkout functionality.

Member 04 develops order management functionality.

Use agreed interfaces to minimize dependencies.

Temporary test fixtures are permitted for
isolated testing, but must not replace
the final integrated functionality.

### Phase 3 - Individual Verification

Each member must:

- Review their implementation.
- Check changed files.
- Run relevant backend tests.
- Run relevant frontend tests.
- Validate ownership and authorization.
- Verify error handling.
- Document remaining limitations.
- Create meaningful Git commits.

### Phase 4 - Pull Requests

Each member opens a pull request targeting:

develop/sprint-2

Pull requests must include:

- Feature summary.
- Changed files.
- API changes.
- Database changes.
- Actual test results.
- Screenshots where relevant.
- Known limitations.
- Integration requirements.

Another team member should review the changes
before integration.

### Phase 5 - Integration

Recommended integration order:

1. Product model and seller functionality.
2. Buyer catalogue integration.
3. Shopping cart functionality.
4. Order management functionality.
5. Shared routing and checkout integration.
6. End-to-end verification.

Resolve merge conflicts carefully.

Do not overwrite another member's implementation
without reviewing the affected functionality.

### Phase 6 - Final Verification

After integration:

- Apply migrations to an isolated test database.
- Start the actual backend.
- Start the frontend in API mode.
- Verify authentication.
- Execute the complete marketplace workflow.
- Run relevant automated tests.
- Run frontend build and lint checks.
- Document actual results.

Do not merge unverified changes into main.

## 9. Git Branching Strategy

main:
Stable project branch.

develop/sprint-2:
Shared Sprint 2 integration branch.

Individual branches:

- feature/sprint2-seller
- feature/sprint2-buyer
- feature/sprint2-cart
- feature/sprint2-orders

Rules:

- Create individual branches from develop/sprint-2.
- Work only on the assigned feature branch.
- Do not push directly to main.
- Do not force push.
- Do not rewrite another member's history.
- Review changes before committing.
- Use pull requests for integration.
- Preserve meaningful individual commit history.
- Do not merge without appropriate review.

## 10. Individual Contribution Requirements

Every member must contribute genuine work.

Expected contribution evidence includes:

- Feature implementation.
- Source-code changes.
- Automated tests.
- Bug fixes.
- Documentation improvements.
- Pull request descriptions.
- Code review participation.
- Individual demonstration of assigned features.

Each member must understand their own code.

Do not fabricate commits or misrepresent
another person's work as individual contribution.

Use the actual contributor's Git identity.

Pair programming contributions should be
acknowledged accurately.

AI-assisted implementation must be reviewed
and understood by the responsible member.

Follow applicable university assessment rules
regarding AI-assisted development.

## 11. Commit Guidelines

Use descriptive and scoped commit messages.

Examples:

feat(seller): add product management interface

fix(catalogue): align product API contract

feat(cart): implement quantity update operation

feat(checkout): add delivery information form

feat(orders): implement transactional order creation

test(orders): verify inventory rollback

docs: update Sprint 2 integration instructions

Commit only meaningful completed changes.

Do not create artificial commits solely to
increase contribution statistics.

## 12. Shared File Ownership

The following files require coordination:

- frontend/src/app/App.jsx
- backend/app/main.py
- backend/app/models/__init__.py
- Shared navigation components.
- Shared API client.
- Authentication modules.
- Database configuration.
- Dependency manifests.
- Shared API documentation.

The integration lead coordinates changes to
shared application registration and routing.

The integration lead role does not replace
individual feature responsibilities.

## 13. AI Agent Development Workflow

Every coding agent must:

1. Verify the current branch.
2. Read AGENTS.md.
3. Read the assigned member task file.
4. Read relevant API and database contracts.
5. Inspect relevant existing source code.
6. Identify dependencies and shared files.
7. Provide a concise implementation plan.
8. Implement only the assigned scope.
9. Execute relevant tests.
10. Review the final changes.
11. Report actual implementation results.

Avoid loading unrelated project files.

Avoid repeatedly reading unchanged context.

Maintain a concise task progress summary.

Do not generate unnecessary architecture,
dependencies or duplicate functionality.

Do not automatically push, merge or deploy.

## 14. Testing Strategy

### Backend Testing

Use the existing Pytest architecture.

Verify:

- Authentication.
- Product ownership.
- Product validation.
- Catalogue retrieval.
- Cart ownership.
- Cart calculations.
- Checkout validation.
- Order creation.
- Stock deduction.
- Transaction rollback.
- Duplicate checkout prevention.
- Fulfillment ownership.
- Order status transitions.
- Cancellation consistency.

### Frontend Testing

Use existing Vitest and Playwright tooling.

Verify:

- Seller product management.
- Marketplace catalogue.
- Product details.
- Cart operations.
- Checkout.
- Buyer order history.
- Seller order management.
- Error handling.
- Responsive behavior.

### PostgreSQL Verification

Use isolated PostgreSQL databases for:

- Migration testing.
- Transaction behavior.
- Row locking.
- Concurrent checkout.
- Inventory consistency.
- Cancellation safety.

SQLite tests alone are insufficient to
verify PostgreSQL concurrency behavior.

Never use real customer data for testing.

## 15. End-to-End Acceptance Criteria

The team must demonstrate:

1. Seller logs into the system.
2. Seller creates a product.
3. Product persists in the database.
4. Buyer logs into the system.
5. Buyer discovers the actual product.
6. Buyer views product details.
7. Buyer adds the product to the cart.
8. Buyer reviews the cart total.
9. Buyer provides delivery information.
10. Buyer submits checkout.
11. A persistent order is created.
12. Inventory is deducted correctly.
13. Seller views the relevant order.
14. Seller updates fulfillment status.
15. Buyer views the updated status.

Use actual integrated functionality.

Do not present mock data as live data.

Do not claim incomplete acceptance criteria
have been achieved.

## 16. Evaluation Evidence

Prepare the following evidence for Sprint 2:

- Sprint objectives.
- Client feedback.
- Business workflow improvements.
- Updated system architecture.
- Individual task allocation.
- GitHub branches and commits.
- Individual pull requests.
- Database schema and migrations.
- API documentation.
- Working feature demonstrations.
- Actual automated test results.
- Known limitations.
- Next development recommendations.

Maintain evidence of actual development
activities and client communication.

Do not fabricate dates, client approvals,
test results or completed functionality.

## 17. Risk Management

### API Contract Mismatch

Mitigation:
Use shared API contracts and verify actual
request and response schemas.

### Merge Conflicts

Mitigation:
Define file ownership and use feature branches.

### Database Migration Conflicts

Mitigation:
Coordinate migration numbers and apply
migrations in the agreed sequence.

### Inventory Inconsistency

Mitigation:
Use transactions, row locking and constraints.

### Unauthorized Resource Access

Mitigation:
Enforce role and ownership validation.

### Incomplete Features

Mitigation:
Prioritize the minimum working MVP.

### Mock Data Dependency

Mitigation:
Verify final features using actual backend APIs.

### Limited Development Time

Mitigation:
Avoid unnecessary features and prioritize
end-to-end business functionality.

### AI-generated Code Risks

Mitigation:
Review generated code, execute tests and
require members to understand their changes.

## 18. Definition of Done

A feature is complete only when:

- The assigned functionality is implemented.
- Existing functionality is preserved.
- Required integrations work.
- Input validation is implemented.
- Ownership rules are enforced.
- Relevant tests are executed.
- Actual test results are documented.
- Known limitations are recorded.
- The responsible member understands the code.
- Changes are reviewed through a pull request.

The sprint is complete only when the integrated
marketplace workflow satisfies its agreed
acceptance criteria.

## 19. Deferred Work

If a feature cannot be completed within
the available development time:

- Document the incomplete functionality.
- Explain the current implementation status.
- Record integration dependencies.
- Identify the remaining technical work.
- Move the feature to the next development phase.

Do not implement unsafe shortcuts solely
to satisfy the evaluation deadline.

## 20. Document Status

This document is the proposed shared
Sprint 2 development plan.

It must be synchronized with:

- AGENTS.md
- PROJECT_CONTEXT.md
- BUSINESS_WORKFLOW.md
- API_CONTRACTS.md
- DATABASE_SCHEMA.md
- Individual member task documents

Final architecture decisions require
team confirmation.

This document does not certify that
proposed functionality has been implemented.
