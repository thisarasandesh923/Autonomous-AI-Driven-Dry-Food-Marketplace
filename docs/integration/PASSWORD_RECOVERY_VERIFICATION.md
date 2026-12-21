# Password recovery verification record

Local verification on 21 December 2026 covered recovery Stages 05–09 on `feature/forgot-password` at `a20a2841e8f6bf6d6c1fc8c0441855a2901442d1`. The base `develop/sprint-2` pointed to the same commit. All implementation changes remained unstaged. The [runbook](PASSWORD_RECOVERY.md) covers startup, isolation, the API contract, settings and rollback. The [walkthrough](PASSWORD_RECOVERY_DEMO.md) covers the student presentation.

## Gmail integration verification on 21 December 2026

The local run on the same branch and HEAD preserved the 418-case baseline and added 45 backend cases. Counts exclude repeated runs used to verify CI selection.

| Suite | Passed | Failed | Skipped | Blocked |
| --- | ---: | ---: | ---: | ---: |
| Pytest including PostgreSQL, worker and mocked Gmail | 294 | 0 | 0 | 0 |
| Vitest | 117 | 0 | 0 | 0 |
| Chrome recovery with Mailpit | 10 | 0 | 0 | 0 |
| Marketplace browser regressions | 36 | 0 | 0 | 0 |
| Frontend demo browser regressions | 6 | 0 | 0 | 0 |
| **Total** | **463** | **0** | **0** | **0** |

- Verified Python 3.14, Node 24, isolated PostgreSQL 17.11 and Mailpit after Docker Desktop startup. Both demo launchers started with empty queues and stopped on simulated Enter. Gmail startup used in-memory fixture settings and a blocked SMTP constructor. No remaining worker, API or Vite process was detected. Verification still found two synthetic development users and zero public test users.
- Mocked both Gmail transports, authentication and delivery errors, certificate checks, recipient enforcement on both messages, configuration rotation and removal. Inspected plain text and escaped HTML. No authenticated Gmail session, external delivery or Gmail client rendering was tested. Complete the [live checklist](GMAIL_SMTP_SETUP.md) privately.
- Git exclusion and missing-file refusal were checked on Windows. A suspected App Password in uncommitted documentation was redacted. Treat it as exposed and revoke it in Google. Use a fresh code for configuration.
- The production recovery build and ESLint passed. Prettier with automatic end-of-line detection flagged only the existing unrelated frontend/API_CONTRACTS.md. Starlette reported the existing TestClient deprecation warning.
- Parsed the workflow locally. The normal backend job collects all tests. In PostgreSQL integration the existing guarded service runs the main selection and a separate Compose instance runs the two recovery integration modules. Locally exercised both selections against the authorized recovery test instance with CI flags. The 228 and 66 passing cases produced the same combined inventory as all 294 cases through the sanitized reporter. Playwright CI also provisions recovery Compose and runs the Mailpit flow in Chromium. Hosted Actions and fresh Linux provisioning remain unverified. No Gmail credentials are required.
- No migrations, HTTP contracts or marketplace UI changed for Gmail. No release, commit, push or deployment was performed.

## Earlier baseline results

| Suite | Passed | Failed | Skipped | Blocked |
|---|---:|---:|---:|---:|
| Pytest, including PostgreSQL and migration tests | 249 | 0 | 0 | 0 |
| Vitest, 15 files | 117 | 0 | 0 | 0 |
| Chrome recovery scenarios and responsive checks | 10 | 0 | 0 | 0 |
| Chrome API and marketplace regressions | 36 | 0 | 0 | 0 |
| Chrome frontend demonstration regressions | 6 | 0 | 0 | 0 |
| **Total automated tests** | **418** | **0** | **0** | **0** |

- The 20 previously skipped regression tests required an explicitly selected integration database. They ran with the verified recovery adapter on temporary PostgreSQL schemas. No native, CI or shared database credentials were used.
- Recovery tests exercised rollback after the password update, expiry during hashing, concurrent reset and login, old JWT rejection, preserved cross-account access, lease recovery, retry limits and ambiguous delivery. Both roles completed the real flow through SMTP and Mailpit. Tests removed their own messages by matching the temporary recipient and exact subject.
- The browser checked seven widths from 320 to 1440 pixels with keyboard and axe assertions. See `frontend/test-results/recovery-ui/` for 31 local screenshots. Browser checks cover Chrome, with automated accessibility checks and visual inspection. Manual screen-reader, other browser and real-device certification remain outside this run.
- Production Vite build, ESLint with zero warnings, changed-file Prettier and `git diff --check` passed. The repository has no independent type-check script. The dedicated Docker persistence scenario targets a different development cluster and restarts services. It was inapplicable here and is excluded from the totals.
- The full frontend Prettier check reported 99 files. With `--end-of-line auto`, only the unchanged `frontend/API_CONTRACTS.md` failed. The same document also failed when checked directly from HEAD. Unrelated files and Git line-ending settings were left alone.
- Starlette warned that its TestClient integration with httpx is deprecated. One intermediate Windows run logged a connection reset when a client disconnected. The final recovery rerun passed without that diagnostic. No package was installed.
- Earlier test runs exposed a Windows Node shim leaving Vite alive, mismatched currency settings in checkout tests, session restoration discarding recovery state and narrow-screen menu wrapping. The runner now controls the actual Node binary and uses the existing regression currency. Recovery state is independent of cart remounts. The mobile header now has a browser alignment assertion.

## Commands

Use Windows PowerShell 5.1 in the repository root with the isolated Docker services running. The Vitest output filter used during verification displays summaries and diagnostics without printing form values. The test commands below invoke the same project executables.

```powershell
$python = '.\backend\.venv\Scripts\python.exe'
& $python -B .\backend\scripts\password_recovery.py resume
& $python -B .\backend\scripts\password_recovery.py verify
& $python -B .\backend\scripts\recovery_runtime.py test
& $python -B .\backend\scripts\recovery_runtime.py e2e
& $python -B .\backend\scripts\recovery_runtime.py browser-tests
& $python -B .\backend\scripts\recovery_runtime.py demo-tests
git diff --check
Push-Location .\frontend
try {
    .\node_modules\.bin\vitest.cmd run
    .\node_modules\.bin\eslint.cmd . --max-warnings 0
    .\node_modules\.bin\prettier.cmd --check src/pages/PasswordRecoveryPages.jsx src/pages/PasswordRecoveryPages.test.jsx src/pages/LoginPage.jsx src/components/ui/FormField.jsx src/components/ui/PasswordInput.jsx src/features/auth/validation.js src/features/auth/passwordRecovery.js src/features/auth/LoginForm.jsx src/app/App.jsx src/components/marketplace/Icon.jsx src/api/client.js src/styles/marketplace.css e2e/auth-integration.spec.js e2e/cart.spec.js e2e/seller-integration.spec.js e2e/seller-postgres.spec.js e2e/password-recovery.spec.js e2e/safe-reporter.js playwright.recovery.config.js index.html
    $env:VITE_PASSWORD_RECOVERY_ENABLED = 'true'
    $env:VITE_API_URL = 'http://127.0.0.1:58102'
    $env:VITE_DATA_MODE = 'api'
    .\node_modules\.bin\vite.cmd build
    .\node_modules\.bin\prettier.cmd --check .
    .\node_modules\.bin\prettier.cmd --check . --end-of-line auto
} finally {
    Pop-Location
}
```

Use a dedicated PowerShell window so the build variables end with that session. The last two formatting commands reproduce the baseline issue.

## Working tree inventory

Git counts the prior uncommitted stages together with this feature. The tracked diff covers 29 files, 336 added lines and 68 removed lines. Git additionally reports 27 untracked source, test, configuration and documentation files. Ignored private configuration, build output and screenshots are separate.

### Created in Stages 05–09

- `backend/app/core/password_recovery.py`
- `backend/app/core/recovery_config.py`
- `backend/app/core/recovery_mail.py`
- `backend/app/core/recovery_mail_worker.py`
- `backend/app/core/recovery_rate_limits.py`
- `backend/app/routers/password_recovery.py`
- `backend/app/schemas/password_recovery.py`
- `backend/scripts/recovery_runtime.py`
- `backend/tests/expire_recovery_fixture.py`
- `backend/tests/test_password_recovery.py`
- `docs/integration/PASSWORD_RECOVERY.md`
- `docs/integration/PASSWORD_RECOVERY_DEMO.md`
- `docs/integration/PASSWORD_RECOVERY_VERIFICATION.md`
- `frontend/e2e/password-recovery.spec.js`
- `frontend/e2e/safe-reporter.js`
- `frontend/playwright.recovery.config.js`
- `frontend/src/features/auth/passwordRecovery.js`
- `frontend/src/pages/PasswordRecoveryPages.jsx`
- `frontend/src/pages/PasswordRecoveryPages.test.jsx`

### Extended in Stages 05–09, including earlier untracked setup files

- `backend/.env.password-recovery.example`
- `backend/app/core/dependencies.py`
- `backend/app/core/security.py`
- `backend/app/db/database.py`
- `backend/app/main.py`
- `backend/app/routers/auth.py`
- `backend/app/schemas/user.py`
- `backend/scripts/password_recovery.py`
- `backend/tests/final_postgres.py`
- `backend/tests/live_api.py`
- `backend/tests/postgres_fullstack.py`
- `backend/tests/test_password_recovery_environment.py`
- `docs/integration/PASSWORD_RECOVERY_SETUP.md`
- `frontend/.env.example`
- `frontend/e2e/auth-integration.spec.js`
- `frontend/e2e/cart.spec.js`
- `frontend/e2e/seller-integration.spec.js`
- `frontend/e2e/seller-postgres.spec.js`
- `frontend/index.html`
- `frontend/src/api/client.js`
- `frontend/src/app/App.jsx`
- `frontend/src/components/marketplace/Icon.jsx`
- `frontend/src/components/ui/FormField.jsx`
- `frontend/src/components/ui/PasswordInput.jsx`
- `frontend/src/features/auth/LoginForm.jsx`
- `frontend/src/features/auth/validation.js`
- `frontend/src/pages/LoginPage.jsx`
- `frontend/src/styles/marketplace.css`

### Preserved from Stages 03–04 without further edits

- `.gitignore`
- `backend/app/models/__init__.py`
- `backend/app/models/password_recovery.py`
- `backend/app/models/user.py`
- `backend/docker-compose.password-recovery.yml`
- `backend/migrations/004_add_password_recovery.sql`
- `backend/tests/docker_postgres.py`
- `backend/tests/test_final_postgres.py`
- `backend/tests/test_password_recovery_migration.py`
