# DryLeaf - Project Context

## 1. Project Overview

Project Name:
DryLeaf - Autonomous AI-Driven Dry Food Marketplace

Institution:
Faculty of Engineering, University of Ruhuna

Project Type:
University Software Engineering Group Project

Team Size:
4 Members

Current Development Phase:
Sprint 2

## 2. Project Vision

DryLeaf aims to provide an AI-driven multi-vendor
marketplace for Sri Lankan dry food products.

The platform aims to support:

- Digital marketplace operations
- Seller and buyer interactions
- Product discovery
- Order processing
- Inventory management
- Automated vendor verification
- Product quality compliance
- AI-driven business intelligence
- Demand forecasting

Advanced AI capabilities are long-term project
objectives and must not be presented as completed
functionality unless actually implemented.

## 3. Repository Information

Repository:
https://github.com/thisarasandesh923/Autonomous-AI-Driven-Dry-Food-Marketplace

Stable Branch:
main

Sprint 2 Integration Branch:
develop/sprint-2

Baseline main commit reviewed:
1e40c0d

## 4. Technology Stack

Frontend:

- React.js
- Vite
- JavaScript
- CSS
- Vitest
- Playwright

Backend:

- Python
- FastAPI
- SQLAlchemy
- Pydantic
- JWT Authentication
- Pytest

Database:

- PostgreSQL

Development Tools:

- Git
- GitHub
- AI-assisted development tools

## 5. Existing Implementation

The following features were identified through
source-code and documentation review.

### Authentication

- Buyer registration
- Seller registration
- User login
- Password hashing
- JWT authentication
- Role-based authorization
- Authenticated user profile
- Frontend session restoration

Two-factor authentication is a proposed feature
and is not currently confirmed as implemented.

### Seller Module

- Seller dashboard
- Product creation backend API
- Seller-specific product retrieval
- Inventory quantity retrieval
- Total product count
- Available stock calculation
- Seller ownership validation
- Seller dashboard API integration

Product management forms, editing and further
inventory management require development.

### Buyer Module

- Buyer dashboard
- Product catalogue interface
- Product search interface
- Product filtering interface
- Product details interface
- Product listing backend API
- Product details backend API
- Product availability filtering
- Product sorting and pagination

Catalogue frontend and backend integration
requires further work.

### Shopping Cart

Existing backend functionality:

- Add items to cart
- Retrieve buyer cart
- Validate available product stock
- Calculate item subtotals
- Calculate total cart value
- Enforce buyer-specific cart ownership

Remaining work:

- Frontend cart integration
- Cart page
- Update cart quantities
- Remove cart items
- Checkout workflow

### AI Features

- Demand forecasting UI prototype
- Demonstration charts and sample data

No functional AI forecasting engine has been
confirmed in the reviewed baseline.

### Testing

The repository contains:

- Authentication tests
- Product API tests
- Seller dashboard tests
- Cart tests
- Frontend component tests
- Browser integration tests

Existing test suites must be executed before
claiming that all tests pass.

## 6. Known Technical Issues

### Catalogue Data Contract Mismatch

The existing frontend catalogue expects a
different product response structure from
the current backend implementation.

The frontend includes fields such as:

- variants
- price_minor
- currency
- destinations

The backend currently uses a simpler product
model containing fields such as:

- pack_size
- price
- stock_quantity

Review actual schemas and align the frontend
and backend through agreed API contracts.

Do not introduce duplicate product models
without team approval.

### Demo Data Usage

Frontend development mode defaults to demo data
unless explicitly configured otherwise.

Demonstration data must remain separate from
actual database-backed functionality.

The final Sprint 2 workflow should be verified
using the real backend and isolated test data.

### Shopping Cart Integration

The backend supports basic cart operations.

The product purchase interface currently does
not connect the Add to Cart button to the
actual shopping cart API.

### Order Management

A complete order management system has not
been identified in the reviewed baseline.

Order creation, order history, seller order
management and order tracking require development.

## 7. Client Feedback

Following the initial project review, the
client recommended:

- Strengthening the complete business workflow
- Improving the buyer journey
- Improving the seller journey
- Developing order and payment workflows
- Improving delivery and feedback processes
- Developing seller and admin interfaces
- Demonstrating meaningful AI-driven features
- Prioritizing a functional marketplace MVP
- Maintaining proper project documentation
- Maintaining clear Git commit history
- Following secure authentication practices

Sprint 2 development should prioritize a
functional marketplace business workflow.

## 8. Sprint 2 Target

Target workflow:

Seller Registration and Login
-> Seller Product Management
-> Buyer Product Discovery
-> Shopping Cart
-> Checkout
-> Order Creation
-> Seller Order Processing
-> Buyer Order Tracking

This represents the proposed Sprint 2 target,
not the current completed implementation.

## 9. Team Responsibilities

Member 01:
Seller and Product Management

Member 02:
Buyer Marketplace and Catalogue Integration

Member 03:
Shopping Cart and Checkout

Member 04:
Order Management and Tracking

Each member must follow their assigned task
documentation and shared API agreements.

## 10. Scope Boundaries

Sprint 2 must prioritize:

- Functional marketplace workflow
- Frontend and backend integration
- Database consistency
- Resource ownership and authorization
- Input validation
- Testing
- Individual contributions

The following may be deferred to future phases:

- Live payment gateway integration
- Advanced AI forecasting
- Automated vendor verification
- Full administrator management system
- External delivery provider integration
- Advanced recommendation engines

Any simulated payment or delivery functionality
must be clearly identified as such.

## 11. Existing Repository Documentation

Review relevant sections of:

- README.md
- INTEGRATION.md
- MARKETPLACE.md
- SELLER_INTEGRATION.md
- frontend/README.md
- frontend/API_CONTRACTS.md
- frontend/FRONTEND_ONLY_CHANGELOG.md

Some existing documentation describes earlier
implementations and may be outdated.

Actual source code and verified API behavior
take priority over outdated documentation.

## 12. Development Principles

- Preserve existing working features.
- Extend the current architecture.
- Avoid unnecessary application rewrites.
- Keep member responsibilities separate.
- Coordinate shared files and database changes.
- Use actual API responses instead of fake data.
- Never expose credentials or secrets.
- Use isolated databases for testing.
- Maintain meaningful Git commits.
- Document actual implementation progress.

## 13. Context Loading Rules

AI agents should read:

1. Root AGENTS.md
2. This project context file
3. Their assigned member task file
4. Relevant API contracts
5. Relevant database documentation
6. Relevant existing source files

Avoid repeatedly loading unrelated files.

Keep implementation summaries concise.

## 14. Verification Status

This document describes a source-code review
of the existing main branch baseline.

It does not certify runtime functionality,
database connectivity or passing test results.

Update this document when significant project
architecture or implementation changes occur.

## 15. Stage 05A Current Implementation Snapshot

The preceding implementation and target sections describe an earlier
repository baseline. For current Sprint 2 behavior and runtime evidence,
use this snapshot together with the linked integration records.

The integrated marketplace currently includes:

- Public storefront and buyer/seller registration and login using the
  existing JWT authentication and role checks.
- An authenticated buyer catalogue with search, filters, product
  details, availability, cart, checkout, order confirmation and order
  tracking.
- Seller Center with a dashboard, owned-product creation and
  management, stock and availability, and seller fulfillment status
  updates.
- PostgreSQL-backed order creation and seller-specific fulfillments;
  inventory changes use the existing transaction and ownership rules.
- A separate local Docker PostgreSQL development/test environment.
  The native PostgreSQL test path remains supported.

The frontend is React, Vite, JavaScript and CSS. The backend is Python,
FastAPI, SQLAlchemy and Pydantic, with PostgreSQL and the existing JWT
authentication. Backend, unit, lint/build and browser verification
evidence is recorded in
[`integration/DOCKER_POSTGRES_SETUP.md`](integration/DOCKER_POSTGRES_SETUP.md)
and the current
[`integration/MARKETPLACE_UX_PLAN.md`](integration/MARKETPLACE_UX_PLAN.md).

Payment remains simulated with `TEST_PAYMENT`; no real payment is
processed. Automated vendor verification, quality-compliance
automation, functional AI forecasting or recommendations, full
administrator functionality, and external courier integration remain
deferred. Seller fulfillment responses still omit payment status; see
[`ORDER_INTEGRATION.md`](../ORDER_INTEGRATION.md).
