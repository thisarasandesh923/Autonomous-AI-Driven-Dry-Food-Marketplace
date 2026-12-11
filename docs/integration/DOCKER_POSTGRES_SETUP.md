# Docker PostgreSQL development and integration target

Stage 04E.2 provides a local PostgreSQL target for Windows development and verified integration tests. It uses the repository's existing PostgreSQL schema and migrations; it does not replace the native PostgreSQL workflow or change application migrations.

## Prerequisites

This runner is Windows-specific and requires:

- Windows PowerShell and Python available on `PATH`.
- Node.js and npm available on `PATH` for the Vite website and browser checks.
- Docker Desktop running in Linux-container mode, with Docker Compose v2 and support for the pinned `linux/amd64` image.
- Host ports `55433` (PostgreSQL), `8000` (API), and the selected Vite port (`5173` or `55173`) available.
- Chrome installed for Chromium-channel Playwright checks.

The recorded Stage 04E.2 environment used Python `3.14.0`, Node.js `24.12.0`, npm `11.6.2`, and Playwright `1.64.1`. Other versions were not certified by that checkpoint.

## Fresh clone setup

From a fresh clone, install dependencies using the repository's existing requirement files and npm lockfile:

```powershell
# Replace this example path with the actual clone location.
Set-Location -LiteralPath 'D:\projects\DryLeaf-Buyer'
python --version
node --version
npm --version

python -m venv .\backend\.venv
& .\backend\.venv\Scripts\python.exe -m pip install -r .\backend\requirements-dev.txt

Push-Location .\frontend
npm ci
Pop-Location
```

Then provision as described below. On a fresh machine with no existing DryLeaf Compose resources or volume, the provisioner creates protected credentials for the current Windows account and an empty development/integration database pair. A teammate does not need another machine's credentials or data. The local system identifier is unique to that Docker data volume.

## Target and isolation

- PostgreSQL `17.11`, pinned to image digest `sha256:996e9dc583ba9f0265a2c75547a9c95fb22c251e394749cab205a0a00e1856a1`.
- Loopback endpoint `127.0.0.1:55433`; Compose project `dryleaf-marketplace-pg`; service `postgres`.
- Persistent named volume `dryleaf-marketplace-postgres-data`.
- System identifier for the currently provisioned machine: `7717951785901502502`. A fresh machine provisions a different identifier; do not copy or expect this local identity.
- `dryleaf_sprint2_integration` is used by guarded tests; `dryleaf_development` is used by the local website.
- Integration, development, and bootstrap credentials are generated locally under `%LOCALAPPDATA%\DryLeaf\marketplace-postgres`. The provisioner protects this directory for the current Windows user and SYSTEM. Do not print, copy, or commit its contents.

The integration app role can read and modify application data in the integration database but cannot create objects in the public schema. The test-admin role can create isolated test schemas there, but is not a superuser and cannot connect to the development database. The development app role can access only the development database. `CONNECT` is revoked from `PUBLIC` on the DryLeaf databases and `template1`; app and test roles cannot connect to the bootstrap `postgres` database. The native PostgreSQL guards remain the default; Docker is selected only when the runner explicitly sets `DRYLEAF_PG_TARGET=docker`.

## Already-provisioned machine

Use the Windows account that provisioned the local Docker target. Credentials are bound to that account's `%LOCALAPPDATA%` ACL and are not intended to be copied between users. Verify the target, then start the application:

```powershell
Set-Location -LiteralPath 'D:\projects\DryLeaf-Buyer'
& .\backend\scripts\start_marketplace.ps1 -Mode verify
& .\backend\scripts\start_marketplace.ps1 -Mode serve
```

`-Mode provision` is also safe to rerun for the already-approved target: it verifies the identity and reapplies the restricted database connection grants. Do not create a second Compose project or replace the named volume.

## First-time database provisioning

Run in a non-elevated Windows PowerShell from the repository root:

```powershell
Set-Location -LiteralPath 'D:\projects\DryLeaf-Buyer'
& .\backend\scripts\start_marketplace.ps1 -Mode provision
& .\backend\scripts\start_marketplace.ps1 -Mode verify
```

On first use, provisioning checks that port `55433` and the dedicated Docker project and volume are unused, creates protected credentials, pulls the pinned image, creates the two databases and least-privilege roles, and initializes the existing user model and migrations 001–003. On later provisioning runs it checks the approved image, container, volume, and system identity, reapplies the restricted database connection grants, then verifies both databases. It never adopts an unapproved existing volume or resets data.

The approval record pins the container, image, volume creation time, endpoint, PostgreSQL version, and system identifier. If an identity check fails, stop and inspect the target; do not remove the volume or use `docker compose down -v`. Replacing a container or cluster requires the explicit reapproval flow and a separately reviewed identity.

## Run the application and checks

```powershell
# Starts the approved DB if needed, verifies the development DB, then starts API and Vite.
& .\backend\scripts\start_marketplace.ps1 -Mode serve

# In another terminal, with the same repository and protected per-user credentials:
& .\backend\scripts\start_marketplace.ps1 -Mode verify
& .\backend\scripts\start_marketplace.ps1 -Mode pytest
$env:PLAYWRIGHT_CHANNEL = 'chrome'
& .\backend\scripts\start_marketplace.ps1 -Mode browser
& .\backend\scripts\start_marketplace.ps1 -Mode persistence
```

Open `http://127.0.0.1:5173` in `serve` mode. Press Ctrl+C in that terminal to stop the API and Vite; PostgreSQL remains running. To stop only the database while retaining both databases and its named volume:

```powershell
& .\backend\scripts\start_marketplace.ps1 -Mode stop
```

`pytest` disables pytest's cache provider (`-p no:cacheprovider`) and targets only the approved integration database. Browser mode runs the PostgreSQL-backed Chrome scenarios on a dedicated Vite instance at `http://127.0.0.1:55173`. Persistence mode creates synthetic seller/buyer accounts and a listing in the development database, then checks browser refresh, frontend/backend restarts, and a Compose stop/start. Those synthetic development records are intentionally retained.

The runner sets `VITE_DATA_MODE=api` and explicit PostgreSQL connection variables for the API process. The API connector rejects unapproved host/database/role combinations and verifies the Docker identity; it has no SQLite or demo fallback. Demo mode remains a separate frontend option and is not used by the guarded Docker workflow.

## Troubleshooting

- **Docker is unavailable:** Start Docker Desktop and confirm `docker info` and `docker compose version` succeed before provisioning.
- **Port `55433` is occupied:** The Docker target uses a fixed loopback port that may conflict with the separate native PostgreSQL target. Identify the owner; do not stop an unknown database or change the approved port.
- **A DryLeaf container or volume exists but this account has no credentials:** Provisioning deliberately refuses to adopt it. Stop and ask the integration lead to inspect and approve the existing state; do not remove the volume or copy credentials.
- **Image, container, volume, or system identity verification fails:** Do not run destructive Compose commands. `-Mode reapprove` is only for a recreated container with the exact existing image, volume, and system identifier. `-Mode approve-new-cluster` initializes a replacement only after explicit typed confirmation of its new system identifier. Use either only after reviewing the replacement with the integration lead.
- **A Vite or API port is occupied:** Stop the DryLeaf application from its runner terminal, or identify the owner of the conflicting listener before retrying.
- **Python or Node is missing:** Complete the fresh-clone dependency setup above; the PowerShell runner does not install dependencies.
- **The pytest cache directory emits an access warning:** The runner disables pytest's cache provider and `.pytest_cache/` is Git-ignored. No ACL changes or cache deletion are required.

## Cache warning and verification record

The pre-existing `backend/.pytest_cache/` directory was not tracked and Git could not read it due to a Windows access-denied warning. `.pytest_cache/` is now ignored; `git ls-files` confirmed no tracked project files there, and `git status` no longer emits the warning. No cache contents or Windows ACLs were changed. The Docker Pytest runner additionally disables the cache provider.

Stage 04E.2 verification on the approved target:

| Check | Result |
| --- | --- |
| Backend Pytest against Docker PostgreSQL | 148 passed; one existing Starlette/httpx deprecation warning |
| PostgreSQL-backed Chrome integration suite | 35 passed |
| Frontend Vitest | 104 passed across 14 files |
| ESLint and production build | Passed; 94 modules transformed |
| Prettier on changed frontend test/config files | Passed |
| Persistent development-data lifecycle | Four browser refresh checks passed across browser refresh, frontend restart, backend restart, and Compose stop/start; system identifier and named volume were unchanged |
| Full Prettier check | Still reports 55 untouched baseline frontend files; no broad formatting changes were made |

No application migration, dependency, API-contract, or shared authentication changes were made for this target. Cross-member reviews remain a separate integration handoff; these results do not represent their approval.
