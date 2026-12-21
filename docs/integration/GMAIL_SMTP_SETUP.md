# Gmail password recovery demonstration

Use this optional mode for a private demonstration on one Windows PC. The default [Mailpit demo](PASSWORD_RECOVERY.md) captures local mail for `@example.com` on port 58103 (web) and 8025 (inbox). Tests use Mailpit or mocks. Only `gmail-demo` enables real delivery in the local supervisor. It uses the existing API, UI, worker, templates and migration 004.

## Prepare your own account

1. Enable [Google 2-Step Verification](https://support.google.com/accounts/answer/185839). Read [Google's App Password guidance](https://support.google.com/accounts/answer/185833?hl=en). Google recommends modern sign-in when available. This SMTP client uses an App Password. Security-key-only verification, Advanced Protection or a managed account can prevent creation. Use Mailpit if unavailable. Keep account protections enabled.
2. On your private computer, visit [App Passwords](https://myaccount.google.com/apppasswords). Sign in, create a dedicated entry such as DryLeaf local demo and keep its one-time display private. Never enter your normal Google password in DryLeaf. Do not share the code with teammates, chat, source files or shell history.
3. Use your own primary `@gmail.com` account. The one-entry allowlist requires that exact account for the sender and authorized recipient. Each teammate configures their own. Aliases and additional recipients are intentionally excluded.

## Start on an already provisioned machine

For a new clone follow [fresh setup](PASSWORD_RECOVERY_SETUP.md) first. Start Docker Desktop in Linux container mode. Run the following from the repository root in Windows PowerShell 5.1.

```powershell
$python = '.\backend\.venv\Scripts\python.exe'
$setup = '.\backend\scripts\password_recovery.py'
$runtime = '.\backend\scripts\recovery_runtime.py'
& $python -B $setup resume
if ($LASTEXITCODE -ne 0) { throw 'Resume failed' }
& $python -B $setup verify
if ($LASTEXITCODE -ne 0) { throw 'Verification failed' }
```

On first use or rotation, run the following in that window.

```powershell
& $python -B $runtime configure-gmail
if ($LASTEXITCODE -ne 0) { throw 'Configuration failed' }
```

Enter your Gmail address twice to authorize delivery to yourself. Press Enter for port 587 or choose 465. Enter the 16-character **App Password** at the hidden local prompt. Spaces between groups are removed. The command checks the format and Git exclusion. Only Google can confirm validity when sending. Configuration and launch send no Gmail message.

```powershell
& $python -B $runtime gmail-demo
```

Leave that window running. Open [DryLeaf login](http://127.0.0.1:58101/login) in a browser on this PC. The API is on 58100. Stop any previous `serve` session first.

## Verify live delivery privately

1. Register a buyer with the exact authorized address and a disposable DryLeaf password. Sign in. Leave that session open.
2. In a separate private browser window choose **Forgot password?** and submit the registered address. This action starts the live test. HTTP 202 confirms acceptance only. Unknown, limited and unapproved addresses receive a generic response.
3. In Gmail find **Reset your DryLeaf password**. Check the branding, 15-minute notice, button, alternative link and mobile layout. Open the link on this PC. Avoid screenshots, forwarding or copying the credential. The link uses a fragment on the trusted local origin. The browser clears the fragment immediately. Reopen from the email if you refresh.
4. Set matching new values of 8–128 characters. Confirm the login redirect and **Your DryLeaf password has been changed** in Gmail. Verify its UTC timestamp, sign-out notice, advice and login link. Confirm the old session and old password fail, the new password works and reuse of the reset link fails.
5. Wait for both messages before pressing **Enter** in the launch window. Restart for a seller demo with the same address. Each launch has a fresh schema and signing key. At shutdown the supervisor drops only its own disposable schema. Previous links and demo accounts do not carry over.
6. To return to Mailpit run `& $python -B $runtime demo` and use a fresh synthetic address on 58103. To stop the isolated containers afterward run `& $python -B $setup stop`. Volumes remain intact.

A phone or another PC interprets loopback as itself. Cross-device use requires a separately approved accessible HTTPS site, corresponding API and origin configuration. Keep the development servers private.

## Configuration and security

The worker uses [Google's SMTP settings](https://developers.google.com/workspace/gmail/imap/imap-smtp). The following are effective settings, not shell assignments.

| Setting | Gmail demonstration |
| --- | --- |
| `SMTP_HOST` | `smtp.gmail.com` |
| `SMTP_PORT`, `SMTP_SECURITY` | 587 with STARTTLS by default, or 465 with implicit TLS |
| `SMTP_USERNAME`, `SMTP_FROM` | Same authorized Gmail address |
| `SMTP_PASSWORD` | Private Google App Password |
| `SMTP_TIMEOUT_SECONDS` | 10 |
| `PASSWORD_RESET_FRONTEND_ORIGIN` | `http://127.0.0.1:58101` |

The launcher clears inherited settings. Only the worker loads the local Gmail file for delivery. The API and Vite receive no Gmail credentials. The file `backend/.password-recovery/gmail.json` is Git-ignored, ACL-restricted **plaintext**. Any process with your Windows user's file access can potentially read it. Keep the folder out of backups shared with others. Do not use it as production secret storage.

A fresh `gmail_demo_*` schema in `dryleaf_forgot_password_dev` on 127.0.0.1 port 55433 contains the entire demo, including its queue. The worker suppresses other addresses before token issuance and checks the final message and SMTP envelope for both email types. Neither Mailpit queues nor crashed runs are resumed. Only the explicit local mode applies this recipient restriction. Deployment needs approved secret management, HTTPS, sender authorization, monitoring, retention and separate deliverability checks.

## Troubleshooting and revocation

- **Authentication** — A permanent failure can mean a revoked App Password or policy restriction. Confirm the sender, generate a new code and reconfigure. Google revokes App Passwords after a Google account password change. A temporary SMTP failure retries with backoff.
- **TLS or timeout** — Check the PC clock, trust store, firewall and selected port. For manual connectivity diagnosis use `Test-NetConnection smtp.gmail.com -Port 587`. This checks TCP only. Keep certificate verification enabled. Try port 465 through configuration if needed.
- **Missing mail** — Check the worker console, exact registration address, current demo session, Spam, All Mail, filters and conversation grouping. The resend delay is 60 seconds and the default address limit is three per 30 minutes. A 202 does not guarantee inbox placement. An ambiguous timeout can cause duplicate messages. Use the newest link. Notification failures cannot undo the password change.
- **Rotation or removal** — Stop the demo first. Revoke the old entry at [App Passwords](https://myaccount.google.com/apppasswords) by selecting Remove for that entry. Use `& $python -B $runtime configure-gmail` to replace local settings or `& $python -B $runtime remove-gmail` to delete them. Local deletion alone does not revoke access at Google.
- **Testing** — CI and the local test launcher need no Gmail file. Gmail protocol tests mock SMTP. Browser recovery tests use real local Mailpit. See [verification](PASSWORD_RECOVERY_VERIFICATION.md) for evidence and limits.
