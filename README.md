# DryLeaf

DryLeaf is a multi-vendor marketplace for Sri Lankan dry foods. The Sprint 2 MVP supports a public storefront and role-based registration, authenticated buyer shopping, and seller product and fulfillment workflows.

## Supported marketplace journeys

- **Public:** Visit the storefront, learn about the marketplace, and register or sign in as a buyer or seller.
- **Buyer:** Browse and search the live catalogue, inspect product details and availability, manage a cart, submit checkout with simulated `TEST_PAYMENT`, and view order status.
- **Seller:** Use Seller Center to manage owned products and stock, view incoming fulfillments, and update allowed fulfillment statuses.

Checkout and orders use the existing PostgreSQL-backed APIs. The current order flow uses simulated `TEST_PAYMENT`, records `NOT_PAID`, and does not process a real payment.

## Technology

React, Vite, JavaScript, and CSS; Python, FastAPI, SQLAlchemy, and Pydantic; PostgreSQL; JWT authentication; Pytest, Vitest, and Playwright.

Automated vendor verification, product-quality automation, functional AI forecasting/recommendations, a full administrator dashboard, real payment processing, and external courier integration are not part of the verified Sprint 2 MVP.

## Developer documentation

- [Project context](docs/PROJECT_CONTEXT.md)
- [Business workflow](docs/BUSINESS_WORKFLOW.md)
- [Accepted architecture decisions](docs/DECISIONS.md)
- [API contracts](docs/API_CONTRACTS.md)
- [Sprint 2 integration plan](docs/SPRINT_2_PLAN.md)
- [Docker PostgreSQL setup, fresh-clone steps, and verification](docs/integration/DOCKER_POSTGRES_SETUP.md)
- [Order and native PostgreSQL integration notes](ORDER_INTEGRATION.md)
- [Member 01: seller and product management](docs/tasks/MEMBER_01.md)
- [Member 02: buyer marketplace and catalogue](docs/tasks/MEMBER_02.md)
- [Member 03: cart and checkout](docs/tasks/MEMBER_03.md)
- [Member 04: order management and tracking](docs/tasks/MEMBER_04.md)

The Docker setup guide distinguishes a fresh clone from an already-provisioned Windows machine. On an otherwise unused machine, first-time setup creates protected credentials for the current Windows account; do not copy credentials from another developer.
