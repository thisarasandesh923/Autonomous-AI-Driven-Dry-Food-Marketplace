# DryLeaf CI and delivery handoff

A push to `feature/sprint2-ci` or `develop/sprint-2`, or a pull request targeting `develop/sprint-2`, runs [DryLeaf CI](../../.github/workflows/ci.yml). A newer run for the same ref cancels obsolete work. The token has read-only repository contents access. Checkout disables persisted Git credentials. The workflow uses official actions pinned to reviewed commit SHAs. Update each pin deliberately and check the action inputs when upgrading.

## Follow a commit

| Job | Starts after | What to inspect |
| --- | --- | --- |
| Initial CI Check | Trigger | Checkout, Git revision and required directories |
| Frontend CI | Initial check | Node 24, lockfile-based npm cache, clean install, Vitest, ESLint, Vite production build and a SHA-256 fingerprint covering every output file and relative path |
| Backend CI | Initial check | Python 3.14, pip cache keyed on both requirements files, pip check and Pytest with the real database suite disabled |
| PostgreSQL Service Check | Initial check | Independent connectivity, role, version, migration and privilege smoke test using the guarded provisioner |
| PostgreSQL integration | Initial check | Dedicated Ubuntu 24.04 runner, disposable PostgreSQL service, all backend tests including guarded cases |
| Playwright E2E | Initial check | A second Ubuntu 24.04 runner and database, bundled Chromium and system libraries, FastAPI and Vite, followed by separate intercepted-cart and demo suites |
| DryLeaf quality gate | All six preceding jobs | Evaluates every direct dependency with `always()`. Requires six success results and matching backend test inventories |
| Package verified frontend | Gate and frontend | Rebuilds the same commit with a clean install, compares the build fingerprint, and uploads the deliverable |

Each member can open a pull request to the integration branch, open the **Checks** tab, and inspect the job for their change. Seller and catalogue changes should pass the live seller/buyer journey. Cart and order changes should pass replay, ownership, stock and concurrency checks. All jobs apply to each pull request. If the gate or packaging fails, inspect that commit's run before requesting integration.

## How PostgreSQL is guarded

The smoke, PostgreSQL integration and Playwright jobs each get their own job network, exact service ID, private runner VM and randomly assigned loopback host port. Connection values from `job.services.postgres` belong to the provisioning step. YAML anchors reuse the image pin, initialization options, published port and step-level connection settings. The workflow explicitly mounts the database directory on tmpfs and identifies the service with a run/attempt/job label. The guard checks the reported job network and its actual IP without making assumptions about anonymous Docker volume names. GitHub removes the container and network when the job ends. [Service lifecycle](https://docs.github.com/en/actions/tutorials/use-containerized-services/use-docker-service-containers) · [Runner implementation](https://github.com/actions/runner/blob/main/src/Runner.Worker/ContainerOperationProvider.cs)

[ci_postgres_target.py](../../backend/tests/ci_postgres_target.py) requires explicit CI selection, a GitHub-hosted Linux job and no inherited libpq overrides. It inspects the local Docker daemon, image digest, exact container ID, label, health, port mapping, temporary storage and per-cluster system identifier. Every database session checks its client endpoint and queries its server for database, user, server endpoint, version, data directory and system identifier. The cleanup session repeats those checks before dropping its generated schema.

[ci_postgres.py](../../backend/tests/ci_postgres.py) bootstraps through a local peer-authenticated socket inside the inspected container. PostgreSQL initializes with a random password read inside the container. The bootstrap transaction verifies the cluster and HBA rules and disables password login for the bootstrap role. It creates two restricted roles with fresh masked passwords. The integration administrator creates schemas and runs migrations. The application gets DML and sequence access in the migrated public schema, and owns its isolated per-test schemas. The runner verifies password rejection and application privileges. Secrets live in the orchestration process and its intended children. Vite receives frontend settings only. The HTTP server and browser database probes use the application role.

[final_postgres.py](../../backend/tests/final_postgres.py) keeps the native, Docker and CI targets explicit. The user-table bootstrap and migrations 001, 002 and 003 run against real PostgreSQL. Tests verify both fresh and populated-002 upgrades. Order, stock and cart tests exercise real transactions, rollback, idempotency, cancellation and account isolation. The backend unit job may skip the disabled database tests. The PostgreSQL job runs the complete suite with the flag enabled and fails on skips or a missing required test family. The gate compares a digest of every collected case name and class across both backend jobs, detecting accidental deselection even when the remaining tests all pass.

## Browser evidence

The runner starts Uvicorn with the checked connection factory and requires `/db-check` to return the integration database. It starts Vite on port 55173 with API mode, USD synthetic prices and the API at port 8000. CORS allows the matching loopback origin. It checks HTTP readiness and terminates both owned processes on exit. The CI job installs Playwright's Chromium using `playwright install --with-deps chromium`. Local PowerShell and Docker startup commands are documented in [the Docker guide](DOCKER_POSTGRES_SETUP.md).

The PostgreSQL config selects ten specification files, one worker, zero retries and no traces. The seller-center journey registers both roles through public forms, buys the seller's listing, changes quantity, and checks the persisted fulfillment, empty cart and inventory before and after cancellation. The recovery tests forward a real checkout and lose its response, then check replay with the original key and preservation of a later cart addition. Other cases deliberately inject a rejected request, a server error, an invalid image, an expired session or an offline browser. Login and registration include UI-only accessibility and intercepted-error cases. An entire API-mode suite count therefore includes more than database assertions.

The mobile cart spec uses synthetic intercepted success responses and runs separately. The standalone demo spec runs with `VITE_DATA_MODE=demo` and checks frontend behavior without an API. The persistent Compose restart scenario belongs to the Windows Docker workflow and is excluded from the ephemeral CI service.

## Results and troubleshooting

| Event | Result and next action |
| --- | --- |
| A developer pushes | The structure check runs first. Independent test jobs then run concurrently on fresh runners. |
| Frontend or backend test fails | Open that job's first failing assertion. The corresponding sanitized report identifies the test case. The gate fails and delivery skips. |
| PostgreSQL is unhealthy | GitHub fails service initialization. Inspect the service initialization logs for the pinned image, mount, startup and health command. |
| A target identity check fails | The affected operation stops. Compare the reported job context and Docker configuration to the workflow. Start a fresh hosted run after correcting the mismatch. |
| A browser test fails | Open the Playwright step and the failing test name. Check API readiness, request mode, submitted order and the relevant real or intercepted scenario. |
| A dependency is cancelled or skipped | A running gate rejects the result. A cancelled workflow cannot publish a verified artifact. |
| Every check passes | Delivery fingerprints the rebuilt assets and compares them with the frontend job. A mismatch fails packaging. Download the SHA-named artifact from the matching successful run. |

The `frontend-test-results`, `backend-test-results`, `postgres-test-results` and `browser-test-results` artifacts retain sanitized JUnit outcomes for seven days. The report writer copies test names, timing and outcomes. Raw failure payloads, request traces, process environments and database files stay outside artifact paths. Job logs retain failure diagnostics. The verified `dryleaf-frontend-<commit SHA>` artifact retains `dist/` and `build.json` for 14 days. The JSON identifies the exact commit, run, Node version and build fingerprint.

This is continuous delivery. The output is a verified static build using the application's default loopback API endpoint. No production API endpoint or hosting provider has been selected. A future deployment should build and test against an approved staging endpoint, define environment-specific configuration, require promotion approval and retain the last known-good version for rollback. For branch protection, require **DryLeaf quality gate** and **Package verified frontend** on pull requests to `develop/sprint-2` and require member review. Repository settings are operator-owned.

## Checkpoint

The original four-job [run 5](https://github.com/thisarasandesh923/Autonomous-AI-Driven-Dry-Food-Marketplace/actions/runs/48948205811) passed at `c8fbe14`. Guard checkpoint `c3e3215` introduced the CI target. Pipeline checkpoint `c4b6e27` integrated the tests and build. Local checks at these checkpoints produced 150 backend passes, 22 intentionally disabled database cases, 104 frontend passes, clean ESLint and a successful build. Hosted [run 6](https://github.com/thisarasandesh923/Autonomous-AI-Driven-Dry-Food-Marketplace/actions/runs/48953952647) passed all eight jobs at `c2a0bca38f1fe2965edf05ce2d71a75c2f0ea7ef`. It executed 172 backend cases including 22 PostgreSQL cases with zero skips, 104 frontend cases, 35 live-config browser cases, one intercepted mobile cart case and six demo cases. It produced four diagnostic artifacts and the verified frontend package. The following checkpoint applies the verified guard to the historical smoke job, removes its fixed smoke credential and requires matching backend inventories. Use the latest commit's run for operator acceptance.

Baseline limitations include the existing Starlette/httpx warning, roughly 55 previously reported files outside Prettier compliance, missing payment status in seller fulfillment responses, outstanding native-machine runtime verification and outstanding cross-member review. Formatting checks apply to touched frontend files. There are no application API or migration changes in this pipeline.

## Stage 07A — PR 13 checkout-recovery regression

The [failed Playwright job in PR run 8](https://github.com/thisarasandesh923/Autonomous-AI-Driven-Dry-Food-Marketplace/actions/runs/48955419669/job/150572191059) recorded 34 passes and one error. In `buyer recovers a checkout after a lost response and tracks seller fulfillment`, the catalogue response failed to decode at `orders-integration.spec.js:110` with `response.json: Protocol error (Network.getResponseBody): No resource with given identifier found`. The test had yet to reach checkout. The gate rejected the failed job and packaging skipped. [Successful push run 7](https://github.com/thisarasandesh923/Autonomous-AI-Driven-Dry-Food-Marketplace/actions/runs/48954581126) and the failed PR merge commit had the same Git tree.

The buyer dashboard and catalogue both fetch `/products`. The log shows the dashboard's `?sort=newest&page_size=3` response arriving during navigation to the filtered catalogue. The old waiter accepted that response, whose body Chromium discarded with the old document. Commit `7fb2c34739745b9bdf41afe93fb9d64d29d7435c` narrows the waiter to the successful GET with the intended search term, awaits it alongside navigation, then reads the body and checks the seller-created product ID. In ten local Chrome comparisons that deliberately delivered the dashboard response first, the old predicate selected it every time and the corrected predicate read the searched product every time.

All eight jobs passed on the correction in [push run 9](https://github.com/thisarasandesh923/Autonomous-AI-Driven-Dry-Food-Marketplace/actions/runs/48983138263) and [PR run 11](https://github.com/thisarasandesh923/Autonomous-AI-Driven-Dry-Food-Marketplace/actions/runs/48983220040). PR run 11 tested merge candidate `40796452c855b04112f48a57088a378725aee6ae`. Its reports show 104 frontend passes, 150 basic backend passes with 22 intentional skips, 172 passes in the PostgreSQL job, 35 live-config browser passes including checkout recovery, one intercepted cart pass and six demo passes. The integration and browser jobs had zero skips. The verified PR artifact contained the merge candidate SHA and all 15 frontend files matched the tested build fingerprint. Subsequent documentation commits trigger fresh validation on the [PR checks page](https://github.com/thisarasandesh923/Autonomous-AI-Driven-Dry-Food-Marketplace/pull/13/checks).
