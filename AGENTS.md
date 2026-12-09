# DryLeaf - AI Agent Instructions

## 1. Project Identity

Project: DryLeaf - Autonomous AI-Driven Dry Food Marketplace
Institution: Faculty of Engineering, University of Ruhuna
Development Phase: Sprint 2
Team Size: 4 Members

## 2. Technology Stack

- Frontend: React.js, Vite, JavaScript
- Backend: Python, FastAPI
- Database: PostgreSQL
- ORM: SQLAlchemy
- Validation: Pydantic
- Authentication: Existing JWT Authentication
- Testing: Pytest, Vitest, Playwright
- Version Control: Git and GitHub

Preserve the existing technology stack and architecture.

## 3. Sprint 2 Objective

Develop a functional end-to-end marketplace MVP.

Core workflow:

Seller Product Management
-> Buyer Product Discovery
-> Shopping Cart
-> Checkout
-> Order Creation
-> Seller Order Management
-> Buyer Order Tracking

## 4. Context and Token Optimization

- Read this file before starting development.
- Read the assigned member task file.
- Read only documentation relevant to the assigned task.
- Inspect relevant source files before modifying them.
- Avoid repeatedly scanning the entire repository.
- Avoid repeating project context in every response.
- Use concise implementation plans and summaries.
- Do not unnecessarily load generated files, dependencies,
  lockfiles, build outputs, or unrelated source files.
- Maintain a concise progress summary for session handovers.
- Verify documentation against actual source code.
- Do not treat outdated documentation as authoritative.

## 5. Team Responsibilities

Member 01:
Seller and Product Management

Member 02:
Buyer Marketplace and Catalogue Integration

Member 03:
Shopping Cart and Checkout

Member 04:
Order Management and Tracking

Each member must work within their assigned feature scope.

Do not implement another member's assigned functionality
without explicit team approval.

## 6. Development Rules

- Inspect existing implementation before making changes.
- Reuse existing components and services.
- Preserve working functionality.
- Do not rewrite the entire application.
- Follow agreed API contracts.
- Keep code modular and maintainable.
- Avoid unnecessary dependencies.
- Maintain consistent naming conventions.
- Implement appropriate loading, error, and empty states.
- Keep frontend interfaces responsive.
- Separate demonstration data from actual database data.
- Do not fabricate completed features or live metrics.

## 7. Shared File Protection

The following files require team coordination:

- backend/app/main.py
- backend/app/models/__init__.py
- frontend/src/app/App.jsx
- Shared navigation and layout components
- Database configuration
- Authentication and security modules
- Dependency manifests
- Shared API contracts
- Database migration definitions

Do not modify shared files without checking the agreed
ownership and integration plan.

## 8. Security Requirements

- Preserve existing JWT authentication.
- Enforce role-based authorization.
- Enforce buyer and seller resource ownership.
- Validate all requests on the backend.
- Never trust frontend-provided prices or totals.
- Validate stock availability.
- Use database transactions for order creation.
- Prevent unauthorized access to other users' records.
- Never expose credentials, passwords, or tokens.
- Never commit .env files or database credentials.
- Never reset or delete existing database records
  without explicit approval.

## 9. Database Rules

- Use the existing PostgreSQL architecture.
- Review existing models before adding new tables.
- Coordinate schema changes with all relevant members.
- Use version-controlled database migrations.
- Do not silently modify existing database structures.
- Preserve existing records.
- Use isolated databases for destructive testing.
- Prevent negative stock quantities.
- Maintain data consistency and referential integrity.

## 10. Git and Contribution Rules

Integration Branch:
develop/sprint-2

Individual Branches:

- feature/sprint2-seller
- feature/sprint2-buyer
- feature/sprint2-cart
- feature/sprint2-orders

Rules:

- Work only on the assigned feature branch.
- Never push directly to main.
- Never force push.
- Never rewrite another member's commit history.
- Never modify another member's Git author identity.
- Create meaningful commits based on actual work.
- Review git diff before committing.
- Do not commit unrelated changes.
- Use pull requests for integration.
- Do not push or merge without member approval.

## 11. Testing Requirements

- Test all newly implemented functionality.
- Test validation and error handling.
- Test unauthorized access.
- Test resource ownership.
- Test frontend and backend integration.
- Use isolated test data.
- Report actual test results.
- Never claim tests passed unless they were executed.

## 12. Documentation

Shared documentation:

- docs/PROJECT_CONTEXT.md
- docs/BUSINESS_WORKFLOW.md
- docs/API_CONTRACTS.md
- docs/DATABASE_SCHEMA.md
- docs/SPRINT_2_PLAN.md

Individual task documentation:

- docs/tasks/MEMBER_01.md
- docs/tasks/MEMBER_02.md
- docs/tasks/MEMBER_03.md
- docs/tasks/MEMBER_04.md

Read each file when available and relevant.

Existing documentation must be reviewed before introducing
conflicting or duplicate documentation.

## 13. Definition of Done

A task is complete only when:

- Assigned functionality is implemented.
- Relevant frontend and backend components are integrated.
- Security and validation requirements are satisfied.
- Relevant tests have been executed.
- Existing functionality is preserved.
- Documentation is updated.
- Known limitations are recorded.
- The assigned member understands the implementation.
- Changes are ready for pull request review.

## 14. Agent Execution Process

Before implementation:

1. Verify the current Git branch.
2. Read relevant project instructions.
3. Inspect existing source code.
4. Identify dependencies and shared files.
5. Provide a concise implementation plan.

After implementation:

1. Review changed files.
2. Execute relevant tests.
3. Report actual test results.
4. Identify remaining limitations.
5. Suggest meaningful commit messages.
6. Wait for approval before pushing or merging.

## 15. Final Response Format

Keep implementation reports concise.

Include:

- Implementation summary
- Changed files
- Database changes
- API changes
- Test results
- Known limitations
- Integration requirements
- Suggested commit message

Do not repeat unchanged project context.

## 16. Architecture Decision Authority

Read docs/DECISIONS.md before implementing
any assigned Sprint 2 functionality.

Only accepted architecture decisions are
authoritative for implementation.

Accepted decisions take precedence over
conflicting proposed planning decisions.

Read only the relevant documentation sections
and assigned task files to minimize context usage.

Do not introduce independent architecture
decisions without team approval.

Report any conflicting instructions before
modifying source code.
