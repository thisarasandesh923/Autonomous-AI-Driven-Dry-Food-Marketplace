# DryLeaf password recovery

Buyers and sellers use the same email recovery flow. A password change signs the account out on every device. The feature is opt-in. Session version checks apply even when recovery is disabled.

## Run locally on Windows

Use Windows PowerShell 5.1, Docker Desktop with the Linux engine, the existing backend virtual environment, Node.js, installed frontend dependencies and Chrome. Use the [initial setup instructions](PASSWORD_RECOVERY_SETUP.md) only on a new machine that needs provisioning and migration 004. The runtime requires the verified default ports and the existing migration.

After a reboot, start Docker Desktop and wait for its engine. In a PowerShell window run the following from the repository.

```powershell
$python = '.\backend\.venv\Scripts\python.exe'
& $python -B .\backend\scripts\password_recovery.py resume
if ($LASTEXITCODE -ne 0) { throw 'Recovery containers could not resume.' }
& $python -B .\backend\scripts\password_recovery.py verify
if ($LASTEXITCODE -ne 0) { throw 'Recovery verification failed.' }
& $python -B .\backend\scripts\recovery_runtime.py demo
```

The last command supervises FastAPI, the separate mail worker and Vite. Leave it running. Use another PowerShell window to open the app and inbox.

```powershell
Start-Process 'http://127.0.0.1:58103/login'
Start-Process 'http://127.0.0.1:8025'
```

Use [the walkthrough](PASSWORD_RECOVERY_DEMO.md) for a complete demonstration. The isolated `demo` command uses the real API and a fresh test schema. It is separate from the frontend's mock demonstration mode. Use only disposable addresses ending in `@example.com`. Mailpit is local and anyone with access to the inbox can open a live reset link.

**Stop** by pressing Enter in the launch window. The runner stops its three child processes and drops only its own temporary schema. Do this after the password-change message arrives. The inbox persists independently of the schema while Mailpit runs. Leave unrelated messages alone. To stop just the two isolated Docker services without removing containers or volumes, run the following from the repository root.

```powershell
.\backend\.venv\Scripts\python.exe -B .\backend\scripts\password_recovery.py stop
```

### Development alternative

```powershell
.\backend\.venv\Scripts\python.exe -B .\backend\scripts\recovery_runtime.py serve
```

`serve` starts the same three processes on API port 58100 and frontend port 58101 against the persistent development database. Press Enter to stop them. Avoid registering accounts or resetting the two baseline accounts there. The provisioning checks verify their original credentials and require exactly two accounts. Use the disposable Mailpit or Gmail demos for write demonstrations. The worker is launched as `python -B -m app.core.recovery_mail_worker` from `backend` by the supervisor, which supplies the same verified settings as the API. Use the supervisor locally. Running that module alone in an unconfigured shell lacks the isolated settings.

### Isolation

Both databases are on the dedicated PostgreSQL 17 instance at `127.0.0.1:55433`. The runner checks the Docker context, labels, image, volume, loopback bindings, cluster identifier, instance marker, database, role and migrated schema. Each application connection repeats the target and server identity checks before selecting the schema. A missing or invalid test schema fails closed. The original `dryleaf_db` and local host port `5432` are blocked before application connection. The container's internal port is distinct from the host mapping.

- `dryleaf_forgot_password_dev` retains its synthetic buyer and seller.
- `dryleaf_forgot_password_test` hosts unique `recovery_run_*` schemas for browser scenarios, demonstrations and backend integration. Only the temporary schemas receive automated fixtures. An individual browser run has its own signing key. A previous run's JWT cannot authenticate a new account with the same numeric ID.
- Test setup uses the guarded provisioning connection for DDL. The API and worker use the restricted app role. Only migration tests receive schema ownership inside their disposable schema. The expiry probe operates only on a specific temporary address in the verified test schema.
- The supervisor disables dotenv loading, clears inherited database, SMTP and Vite overrides and shares only the public configuration needed by Vite plus test runner metadata. Generated passwords, JWT secrets, synthetic logins and rate keys stay in ignored `backend/.password-recovery/`. Never put a private setting in `VITE_*` or print the environment.

## Authentication and recovery sequence

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as FastAPI
    participant P as PostgreSQL
    participant W as Mail worker
    participant M as Mailpit
    B->>A: POST forgot-password
    A->>P: Count IP and normalized address, enqueue or suppress
    A-->>B: 202 generic confirmation
    W->>P: Claim with lease, lock user and check version
    W->>P: Store digest and 15-minute expiry, commit
    W->>M: Deliver reset email outside transaction
    W->>P: Finish owned lease or schedule retry
    M-->>B: Open link, remove fragment
    B->>A: POST reset-password
    A->>P: Count IP and token, precheck
    A->>A: Hash new password with Argon2
    A->>P: Lock user, revalidate, consume, change hash and version
    A->>P: Revoke siblings, queue notification, commit together
    A-->>B: 200, clear local session and return to login
    W->>M: Send password-change confirmation
```

FastAPI registration and reset share the same 8–128 character policy. Spaces and Unicode are preserved. The React validator counts Unicode code points. Only the email is trimmed and lowercased. An address lookup and committed queue entry precede a minimum 100 ms processing interval for accepted requests. Unknown and limited addresses get a terminal suppressed job without a recipient. This reduces timing differences but cannot guarantee identical network latency under load.

A worker generates `secrets.token_urlsafe(32)` for an eligible delivery. Only its SHA-256 digest goes into PostgreSQL. The opaque credential travels in the intended email's URL fragment on the configured trusted origin. The SPA strips it with history replacement, holds it in component memory and sends it only in the POST body. Opening, refreshing or scanning a link cannot change a password. Refreshing the cleaned page loses the in-memory credential. Reopen the email if the link is still valid.

After a preliminary lookup, Argon2 runs outside the lock. Both issuance and reset take the user lock first. A conditional update uses PostgreSQL wall-clock time after the lock and rejects expiration at equality. The credential must still belong to the account and match its version. Password replacement, version increment, sibling revocation, consumption and creation of one notification commit together. Failure rolls all of them back. Rate counters commit independently.

Login signs HS256 JWTs with a string user ID in `sub`, a 30-minute integer `exp` and an integer `ver` read with the verified password hash. Shared dependencies reject missing or malformed claims, old versions and missing users with HTTP 401. Authorization continues to use the current database role. A login racing with a password change can only issue the stale version if it verified the stale hash. Other users keep their sessions. **Legacy JWTs require a one-time fresh login.** Revocation affects the next authenticated request and does not cancel requests already authorized.

## HTTP contract

Both routes are public JSON POST endpoints. Use `Content-Type: application/json`. Responses carry `Cache-Control: no-store` and `Referrer-Policy: no-referrer`. The frontend also declares a no-referrer policy. No GET route validates or consumes credentials.

### POST /auth/forgot-password

```json
{ "email": "buyer@example.com" }
```

HTTP 202 indicates that the request was accepted. The response is identical for known, unknown and suppressed addresses.

```json
{ "message": "If an account exists for that email, we'll send a password reset link." }
```

### POST /auth/reset-password

These are field placeholders. Supply matching password fields and the credential from the current email.

```json
{
  "token": "<opaque credential from email>",
  "new_password": "<new password>",
  "confirm_password": "<same new password>"
}
```

HTTP 200 requires a fresh login.

```json
{ "message": "Password updated. Please log in again." }
```

Missing, malformed, unknown, expired, used, revoked or version-mismatched credentials return HTTP 400 when submitted with an otherwise usable request.

```json
{ "detail": "This reset link is invalid or no longer usable. Please request a new link." }
```

HTTP 422 covers malformed email and invalid password fields. HTTP 429 includes `Retry-After` in seconds for IP or token limits. HTTP 503 covers disabled or unavailable recovery. SMTP delivery is asynchronous, so a 202 cannot confirm that an inbox received mail. Authentication validation errors omit submitted input and internal details.

## Database and limits

Use the existing [migration 004](../../backend/migrations/004_add_password_recovery.sql) after migrations 001–003. No further schema change is needed.

| Object | Purpose |
|---|---|
| `users.auth_version` | Nonnegative integer, initially zero. Increment once per committed reset. |
| `password_reset_tokens` | User FK, unique 32-byte digest, version, issue time, expiry, use or revocation. |
| `auth_rate_limits` | Atomic counters keyed by scope, HMAC-SHA-256 fingerprint and window start. |
| `auth_mail_jobs` | Job type, user/version reference, schedule, lease, retry count, outcome. No credential or email body. |

| Setting | Default | Behavior |
|---|---:|---|
| `RECOVERY_ADDRESS_LIMIT` | 3 | Reset email jobs per normalized address per 30 minutes. Additional requests still get 202. |
| `RECOVERY_FORGOT_IP_LIMIT` | 20 | Forgot submissions per client IP per 15 minutes. |
| `RECOVERY_TOKEN_LIMIT` | 5 | Submissions per well-formed credential per 15 minutes, including password validation failures. |
| `RECOVERY_RESET_IP_LIMIT` | 20 | Reset submissions per IP per 15 minutes. |

PostgreSQL aligns fixed windows to database time. A burst spanning a boundary may use two windows. The IP limit runs first, including for invalid input. Upserts are shared across processes and remove at most 50 expired counters per operation. Fingerprints are scope-specific and independent of JWT signing. The isolated Uvicorn command ignores forwarding headers. Only enable forwarded client addresses behind an explicitly trusted proxy that replaces incoming headers.

## Worker, email and configuration

The worker selects one due or abandoned job using `FOR UPDATE SKIP LOCKED`. A three-minute UUID lease identifies the owner. Only an unexpired matching lease can finalize an attempt. The worker rechecks the user and version before issuing a credential and skips suppressed or stale requests. It polls at one-second intervals when idle, and backs off for database errors. It releases transactions before SMTP. Templates include plain text and escaped inline-styled HTML. The change notification includes the time in UTC, session invalidation and a trusted login link.

Temporary failures and uncertain outcomes retry after 15, 30, 60 and 120 seconds, up to five attempts. Permanent failures stop immediately. Stored failure codes are limited to safe categories. A crash or timeout after SMTP accepted a message can cause duplicate delivery. Each reset retry may create another valid link. The first successful reset revokes the rest. A notification failure cannot reverse a committed password change. Monitor failed jobs and expired leases using counts, never message contents.

| Setting | Purpose |
|---|---|
| `PASSWORD_RECOVERY_ENABLED`, `RECOVERY_WORKER_ENABLED` | Both default off. Local supervisor enables both. |
| `VITE_PASSWORD_RECOVERY_ENABLED` | Public build flag for the login link and recovery routes. Default false. |
| `PASSWORD_RESET_FRONTEND_ORIGIN` | Trusted origin only. No path, credentials, query or fragment. HTTPS outside loopback. |
| `CORS_ORIGINS` | Comma-separated allowed web origins. The runner sets only its own origin. |
| `VITE_API_URL`, `VITE_DATA_MODE` | Browser API origin and `api` mode for real sessions. |
| `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` | Runner-managed isolated settings. |
| `JWT_SECRET_KEY` | Private HS256 secret shared only by the server processes that need it. |
| `AUTH_RATE_LIMIT_KEY` | Separate high-entropy secret of at least 32 bytes, shared by API processes. |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_SECURITY` | Local `127.0.0.1`, `1025`, `none` only for loopback Mailpit. |
| `SMTP_FROM`, `SMTP_TIMEOUT_SECONDS` | Valid sender address, timeout defaults to 10 seconds, maximum 30. |
| `SMTP_USERNAME`, `SMTP_PASSWORD` | Empty for Mailpit. Private credentials for an approved external worker only. |
| `MAILPIT_UI_PORT` | Local inbox on `8025`. Forwarding and relaying are disabled. |

### Optional Gmail demonstration

Use [the private Gmail guide](GMAIL_SMTP_SETUP.md) for the explicit `configure-gmail`, `gmail-demo` and `remove-gmail` commands. Gmail uses a fresh development schema and port 58101. Only its worker loads the App Password and only the configured sender can receive either message. All other launcher modes stay on local mail. The Gmail guide covers safe rollback, credential rotation and live verification.

## Verification

Stop `demo` first. Run one browser suite at a time from the repository root. The scripts launch and close their own services. The backend suite includes the recovery migration tests and the 20 PostgreSQL regression cases that otherwise need a dedicated integration cluster.

```powershell
$python = '.\backend\.venv\Scripts\python.exe'
& $python -B .\backend\scripts\recovery_runtime.py test
& $python -B .\backend\scripts\recovery_runtime.py e2e
& $python -B .\backend\scripts\recovery_runtime.py browser-tests
& $python -B .\backend\scripts\recovery_runtime.py demo-tests
```

`e2e` covers real Mailpit flows and screenshots. `browser-tests` uses the existing integration suite's USD display setting. `demo-tests` checks frontend mock data. The separate Docker persistence test requires its own persistent cluster and credentials and does not apply here. Playwright disables traces, videos and automatic screenshots, discards test output and reports failed source locations. Only empty-field, fragment-free UI screenshots are retained in `frontend/test-results/recovery-ui/`. Cleanup targets only message IDs for exact random test recipients and never submits an empty ID list.

Run the following from the repository root in a separate PowerShell window. The build variables are public and scoped to that window. The local executables work even where the version manager has no `npm.cmd` shim.

```powershell
Set-Location -LiteralPath .\frontend
.\node_modules\.bin\vitest.cmd run
.\node_modules\.bin\eslint.cmd . --max-warnings 0
.\node_modules\.bin\prettier.cmd --check . --end-of-line auto
$env:VITE_PASSWORD_RECOVERY_ENABLED = 'true'
$env:VITE_API_URL = 'http://127.0.0.1:58102'
$env:VITE_DATA_MODE = 'api'
.\node_modules\.bin\vite.cmd build
```

## Troubleshooting and rollback

- **Identity, port or schema error.** Check Docker Desktop, run `verify`, and confirm dedicated ports. Stop only a runner you started. Do not point the application at the evaluation database, edit `backend/.env`, delete volumes or bypass the guards.
- **No mail.** Check that the worker is ready, the recipient ends in `@example.com`, the correct schema is running, and Mailpit is available. Check the spam folder and wait for the cooldown. Suppressed and unknown requests intentionally look the same. The 60-second resend button is a convenience, independent of the server limits.
- **Invalid link.** Reopen the latest email in the same running environment. Request a new link if the original expired, was used, or belongs to an earlier demo. After an ambiguous network interruption try signing in with the new password before requesting another link.
- **After a forced shutdown.** Verify the containers and inspect any orphaned test schema names with an authorized administrator. Never automatically drop a schema belonging to another run. Normal shutdown removes only the current schema.
- **Before deployment.** Review the [OWASP recovery guidance](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html), approve a separate target and migration plan, verify TLS, trusted origins, sender authorization, reverse-proxy limits, accessible SPA fallback routes, log redaction and worker monitoring. Disable body logging, request traces and analytics on recovery routes. Define retention for expired token digests and completed jobs. Test real mail deliverability separately.
- **Disable or roll back.** Turn off the API flag on all instances and rebuild the UI with the frontend flag off. With recovery disabled the worker suppresses pending reset requests while still processing password-change notifications. Drain notifications before disabling the worker. Review pending jobs before re-enabling. Allow issued credentials to expire. Retain migration 004, the updated hashes and JWT version enforcement. Rolling back to an unversioned JWT verifier can re-enable revoked sessions. Do not restore old passwords or remove recovery tables as an emergency switch.
