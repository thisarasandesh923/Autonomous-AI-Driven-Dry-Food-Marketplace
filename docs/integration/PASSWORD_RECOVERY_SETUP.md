# Password recovery development environment

**For a machine with Stages 03 and 04 already installed**, use the [recovery runbook](PASSWORD_RECOVERY.md) and [evaluation walkthrough](PASSWORD_RECOVERY_DEMO.md). The `resume` action starts existing containers without provisioning, granting permissions or applying migrations. The `demo` action runs the real application against disposable test data. Reserve the two development accounts for baseline checks.

Stage 03 provisions a standalone Docker Compose project for the existing DryLeaf schema. It uses PostgreSQL 17, the SQLAlchemy `User` definition for the initial table, and migrations 001–003. Both databases start with empty marketplace tables. Development has one synthetic buyer and seller. Tests own their fixtures in the empty test database. Stage 04 applies migration 004 separately after provisioning.

## Fresh Windows machine

Use Git, Python 3.14 with the Windows launcher, Node.js 24 with npm, Chrome, Docker Desktop with Compose v2 and the Linux engine. Ensure ports 55433, 1025, 8025 and 58100 through 58103 are free for the dedicated environment. The recovery runtime requires the default bindings. Start in an empty parent directory. Never copy another developer's private configuration.

```powershell
$repository = 'https://github.com/thisarasandesh923/Autonomous-AI-Driven-Dry-Food-Marketplace.git'
git clone --branch feature/forgot-password --single-branch $repository DryLeaf-Sprint2-Evaluation
Set-Location .\DryLeaf-Sprint2-Evaluation
py -3.14 -m venv .\backend\.venv
.\backend\.venv\Scripts\python.exe -m pip install -r .\backend\requirements-dev.txt
Push-Location .\frontend
try {
    $npm = (Get-Command npm -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
    & $npm ci
    if ($LASTEXITCODE -ne 0) { throw 'Frontend installation failed' }
} finally { Pop-Location }
```

Start Docker Desktop. Run the following block and then continue to **Apply and verify migration 004**. Each machine generates its own bootstrap, database, JWT and rate-limit secrets. Never copy private folders or `.env` files. After migration use the [Mailpit runbook and tests](PASSWORD_RECOVERY.md) or [optional Gmail guide](GMAIL_SMTP_SETUP.md). Existing machines use `resume` and `verify` after reboot.

## Initial provisioning, verification and shutdown

Run these PowerShell commands from the repository root using the existing backend virtual environment. Docker Desktop must be running with the Linux engine active.

```powershell
.\backend\.venv\Scripts\python.exe -B .\backend\scripts\password_recovery.py start
.\backend\.venv\Scripts\python.exe -B .\backend\scripts\password_recovery.py verify
```

`start` provisions or resumes the project, verifies the two schemas and grants, and checks that Mailpit received a local synthetic email. Repeated starts reuse the two development accounts and reuse the smoke-test message while it is in the inbox. `verify` checks the schemas, counts, grants and inbox without sending email or writing to either database. `stop` stops the two services and leaves their containers and PostgreSQL volume available for the next start.

| Resource | Default |
|---|---|
| PostgreSQL container | `dryleaf-password-recovery-postgres` |
| PostgreSQL host | `127.0.0.1:55433` |
| Development database | `dryleaf_forgot_password_dev` |
| Test database | `dryleaf_forgot_password_test` |
| PostgreSQL volume | `dryleaf-password-recovery-postgres-data` |
| Mailpit container | `dryleaf-password-recovery-mailpit` |
| SMTP | `127.0.0.1:1025` |
| Mailpit inbox | `http://127.0.0.1:8025` |

The first start selects a nearby free loopback port if a preferred port is occupied. The command output and local configuration report the chosen ports. Mailpit accepts only `example.com` recipients. Relay and forwarding are left disabled.

After your demo has stopped, you can stop just the two containers from the repository root.

```powershell
.\backend\.venv\Scripts\python.exe -B .\backend\scripts\password_recovery.py stop
```

## Local configuration

The script generates independent database and JWT credentials in ignored `backend/.password-recovery/dev.env` and `test.env`. It stores the synthetic logins in `synthetic-logins.json` in the same directory. Windows restricts the new directory to the current user and SYSTEM. Startup and verification output omit credential values. The existing `backend/.env` is left alone.

The setup runner accepts only its recorded ports, loopback host, and exact database/role pairs. It checks Docker labels, container bindings, named data mount, PostgreSQL major version, per-instance marker, and the PostgreSQL system identifier before administrative writes. Each database has a distinct owner without login and a separate application login with data access and no schema creation or access to the other database. Use `open_app` or `connect_verified` for future PostgreSQL recovery test fixtures. Run the offline guard tests independently of either PostgreSQL server:

```powershell
Push-Location .\backend
try {
    .\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider tests/test_password_recovery_environment.py
} finally {
    Pop-Location
}
```

If Docker cannot start, the isolated alternative is a separate PostgreSQL 17 cluster created with `initdb` in a new directory and bound to an unused loopback port. It would need its own instance-identity checks and credentials. The Compose setup has no fallback to the shared database server.

## Apply and verify migration 004

The migration commands require the verified recovery instance at `127.0.0.1:55433`. Apply 004 to the test database and require the PostgreSQL suite to pass before applying it to development. Run these PowerShell commands from the repository root.

```powershell
.\backend\.venv\Scripts\python.exe -B .\backend\scripts\password_recovery.py migrate-test
if ($LASTEXITCODE -ne 0) { throw 'Test migration failed.' }

Push-Location .\backend
try {
    $env:DRYLEAF_RECOVERY_PG_TESTS = '1'
    .\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider tests/test_password_recovery_migration.py tests/test_password_recovery_environment.py
    if ($LASTEXITCODE -ne 0) { throw 'Recovery database tests failed.' }
} finally {
    Remove-Item Env:DRYLEAF_RECOVERY_PG_TESTS -ErrorAction SilentlyContinue
    Pop-Location
}

.\backend\.venv\Scripts\python.exe -B .\backend\scripts\password_recovery.py migrate-dev
if ($LASTEXITCODE -ne 0) { throw 'Development migration failed.' }
.\backend\.venv\Scripts\python.exe -B .\backend\scripts\password_recovery.py verify
```

The runner applies 004 in one transaction, verifies the original account values before committing, and checks the committed schema again. It skips a verified installed migration. The SQL file itself follows the existing one-time migration convention. A direct rerun encounters the existing tables and rolls back when invoked in a transaction.

The recovery application roles have SELECT, INSERT, DELETE, and column-specific UPDATE rights for recovery data. Token digests, job identity, and counter keys cannot be updated by these roles. PostgreSQL generates identity values during inserts without granting direct sequence access. The live migration tests create disposable schemas inside the test database only.

If migration fails inside the transaction, PostgreSQL rolls back its DDL and grants. After a successful commit, keep the additive schema in place while investigating or preparing a corrective migration. Any planned down migration requires separate approval and an assessment of recovery and session-version data. Use the migrated isolated databases when running code on this feature branch.
