"""Exercise the real API, PostgreSQL transactions and queue in per-test schemas."""
import hashlib
import os
import re
import secrets
import smtplib
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, text
from sqlalchemy.exc import SQLAlchemyError

from app.core import password_recovery as recovery, recovery_mail_worker as worker, security
from app.core.recovery_config import Limits, MailSettings
from app.core.recovery_rate_limits import take
from app.db.database import engine
from app.main import app
from app.routers import auth
from app.routers.password_recovery import ACCEPTED, UNUSABLE
from scripts.recovery_runtime import temporary_schema

pytestmark = pytest.mark.skipif(os.getenv("DRYLEAF_RECOVERY_PG_TESTS") != "1",
                                reason="Use recovery_runtime.py test with the isolated PostgreSQL instance.")
EMAIL = "garden@example.com"
FORGOT = "/auth/forgot-password"
RESET = "/auth/reset-password"


@pytest.fixture
def api(monkeypatch):
    engine.dispose()
    with temporary_schema() as schema:
        monkeypatch.setenv("DRYLEAF_RECOVERY_SCHEMA", schema)
        with TestClient(app) as client:
            try:
                yield client
            finally:
                engine.dispose()


@pytest.fixture
def mailbox(monkeypatch):
    messages = []
    monkeypatch.setattr(worker, "deliver", lambda _, msg: messages.append(msg))
    return messages


def scalar(query):
    with engine.begin() as conn:
        return conn.scalar(text(query))


def execute(query):
    with engine.begin() as conn:
        conn.execute(text(query))


def register(api, role="buyer", email=EMAIL):
    secret = secrets.token_urlsafe()
    response = api.post("/auth/register", json=dict(name="Sam <&>", password=secret, role=role, email=email))
    assert response.status_code == 201
    return secret


def login(api, secret, email=EMAIL):
    response = api.post("/auth/login", json=dict(email=email, password=secret))
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.json()["access_token"]}


def submit(api, token, value=None, **changes):
    value = value or secrets.token_urlsafe()
    body = dict(token=token, new_password=value, confirm_password=value)
    return api.post(RESET, json={**body, **changes})


def send(api, mailbox):
    result = api.post(FORGOT, json={"email": "  " + EMAIL.upper() + " "}, headers={"host": "untrusted.example"})
    assert result.status_code == 202 and result.json() == {"message": ACCEPTED}
    assert worker.process_one(engine, MailSettings.load())
    msg = mailbox[-1]
    assert msg["To"] == EMAIL and msg["Subject"] == "Reset your DryLeaf password"
    plain, html = [part.get_content() for part in msg.iter_parts()]
    origin = re.escape(os.environ["PASSWORD_RESET_FRONTEND_ORIGIN"])
    match = re.search(origin + r"/reset-password#token=([A-Za-z0-9_-]{43})\s", plain)
    assert bool(match)
    token = match[1]
    assert "15 minutes" in plain and "Sam &lt;&amp;&gt;" in html
    assert "Reset Password" in html and html.count(token) == 3
    with engine.connect() as db:
        digest, life, version = db.execute(text("""
            SELECT token_digest, expires_at-issued_at, auth_version FROM password_reset_tokens
            ORDER BY id DESC LIMIT 1
        """)).one()
        assert secrets.compare_digest(digest, hashlib.sha256(token.encode()).digest())
        assert life.total_seconds() == 900 and version == 0
        assert all(token not in row for row in db.scalars(text("SELECT to_jsonb(j)::text FROM auth_mail_jobs j")))
    return token


@pytest.mark.parametrize("role,size", [("buyer", 8), ("seller", 128)])
def test_end_to_end(api, mailbox, role, size):
    old = register(api, role)
    previous = login(api, old)
    other = "second@example.com"
    unaffected = login(api, register(api, email=other), other)
    token = send(api, mailbox)
    sibling = send(api, mailbox)
    assert token != sibling
    assert api.get(RESET).status_code == 405
    assert api.get("/auth/me", headers=previous).status_code == 200
    login(api, old)
    password = " " + "🌿" * (size - 2) + " "
    response = submit(api, token, password)
    assert response.status_code == 200 and response.json() == {"message": "Password updated. Please log in again."}
    assert security.verify_password(password, scalar("SELECT hashed_password FROM users WHERE id=1"))
    assert scalar("SELECT auth_version FROM users WHERE id=1") == 1
    assert scalar("SELECT count(*) FROM password_reset_tokens WHERE revoked_at IS NOT NULL") == 1
    assert scalar("SELECT count(*) FROM password_reset_tokens WHERE used_at IS NOT NULL") == 1
    assert api.post("/auth/login", json=dict(email=EMAIL, password=old)).status_code == 401
    assert api.get("/auth/me", headers=previous).status_code == 401
    assert api.get("/auth/me", headers=unaffected).status_code == 200
    current = login(api, password)
    assert api.get("/auth/me", headers=current).json()["role"] == role
    for path, required in (("/seller/dashboard", "seller"), ("/buyer/orders", "buyer")):
        assert api.get(path, headers=previous).status_code == 401
        assert api.get(path, headers=current).status_code == (200 if role == required else 403)
    for unusable in (token, sibling, secrets.token_urlsafe(32), "x", " " * 43, None):
        rejected = submit(api, unusable)
        assert rejected.status_code == 400 and rejected.json() == {"detail": UNUSABLE}
    assert worker.process_one(engine, MailSettings.load())
    changed = mailbox[-1]
    assert changed["Subject"] == "Your DryLeaf password has been changed" and changed["To"] == EMAIL
    for part in changed.iter_parts():
        body = part.get_content()
        assert "UTC" in body and "previous sessions" in body and "/login" in body
        assert not any(value in body for value in (password, token, old, "#token"))
    assert not worker.process_one(engine, MailSettings.load())


def test_generic_public_contract_and_address_suppression(api, mailbox):
    register(api)
    for value in [EMAIL, "unknown@example.com", EMAIL.upper(), EMAIL, EMAIL]:
        start = time.monotonic()
        result = api.post(FORGOT, json={"email": value})
        assert time.monotonic() - start >= 0.099
        assert result.status_code == 202 and result.json() == {"message": ACCEPTED}
        assert result.headers["cache-control"] == "no-store"
        assert result.headers["referrer-policy"] == "no-referrer"
    assert scalar("SELECT count(*) FROM auth_mail_jobs WHERE status='suppressed' AND user_id IS NULL") == 2
    assert scalar("SELECT count(*) FROM auth_rate_limits WHERE scope='forgot_address'") == 2
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: worker.process_one(engine, MailSettings.load()), range(4)))
    assert sum(results) == len(mailbox) == 3
    assert scalar("SELECT count(*) FROM password_reset_tokens") == 3
    assert scalar("SELECT bool_and(length(key_digest)=32) FROM auth_rate_limits")


def test_validation_redaction_flags_and_service_failure(api, monkeypatch):
    old = register(api)
    previous = login(api, old)
    for value in ["", "bad", "   ", None]:
        assert api.post(FORGOT, json=dict(email=value)).status_code == 422
    for path in [RESET, "/auth/register", "/auth/login"]:
        response = api.post(path, json={"new_password": old, "password": old})
        assert response.status_code == (400 if path == RESET else 422)
        assert old not in response.text
    for name in ["PASSWORD_RECOVERY_ENABLED", "AUTH_RATE_LIMIT_KEY"]:
        with monkeypatch.context() as patch:
            patch.delenv(name)
            for path in (FORGOT, RESET):
                assert api.post(path, json={}).status_code == 503
            execute("UPDATE users SET auth_version=auth_version+1")
            assert api.get("/auth/me", headers=previous).status_code == 401
    assert scalar("SELECT count(*) FROM auth_mail_jobs") == 0


def test_confirmation_and_password_boundaries_do_not_consume(api, mailbox):
    register(api)
    token = send(api, mailbox)
    for value in ("a" * 7, "🌿" * 129):
        response = submit(api, token, value)
        assert response.status_code == 422 and value not in response.text and token not in response.text
    assert submit(api, token, confirm_password=secrets.token_urlsafe()).status_code == 422
    assert api.post(RESET, json=dict(token=token, new_password=secrets.token_urlsafe())).status_code == 422
    assert scalar("SELECT used_at IS NULL FROM password_reset_tokens")
    assert submit(api, token).status_code == 200


@pytest.mark.parametrize("case", ["expired", "boundary", "version", "revoked"])
def test_lifecycle_rejections(api, case):
    register(api)
    token = secrets.token_urlsafe(32)
    with engine.begin() as db:
        db.execute(text("""
            INSERT INTO password_reset_tokens(user_id,token_digest,auth_version,issued_at,expires_at,revoked_at)
            VALUES(1,:digest,:version,now()-interval '10 minutes',
                   now()+make_interval(secs => :offset),CASE WHEN :revoked THEN now() END)
        """), dict(digest=hashlib.sha256(token.encode()).digest(), version=int(case == "version"),
                   offset={"expired": -1, "boundary": 0}.get(case, 100), revoked=case == "revoked"))
    response = submit(api, token)
    assert response.status_code == 400 and response.json() == {"detail": UNUSABLE}
    assert scalar("SELECT used_at IS NULL FROM password_reset_tokens")


def test_rollback_after_all_password_writes(api, mailbox):
    previous = register(api)
    token = send(api, mailbox)
    send(api, mailbox)

    def fail_notification(conn, cursor, statement, params, context, many):
        if "INSERT INTO auth_mail_jobs" in statement:
            raise SQLAlchemyError("synthetic fault")

    event.listen(engine, "before_cursor_execute", fail_notification)
    try:
        response = submit(api, token)
        assert response.status_code == 503 and "synthetic" not in response.text
    finally:
        event.remove(engine, "before_cursor_execute", fail_notification)
    login(api, previous)
    assert scalar("SELECT auth_version FROM users") == 0
    assert scalar("SELECT bool_and(used_at IS NULL AND revoked_at IS NULL) FROM password_reset_tokens")
    assert scalar("SELECT count(*) FROM auth_mail_jobs") == 2
    assert scalar("SELECT attempt_count FROM auth_rate_limits WHERE scope='reset_token'") == 1
    assert submit(api, token).status_code == 200


@pytest.mark.parametrize("same", [True, False])
def test_concurrent_reset_only_one_winner(api, mailbox, monkeypatch, same):
    register(api)
    first = send(api, mailbox)
    second = first if same else send(api, mailbox)
    barrier = Barrier(2)

    def synchronized(value):
        barrier.wait(10)
        return security.hash_password(value)

    monkeypatch.setattr(recovery, "hash_password", synchronized)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda token: submit(api, token).status_code, [first, second]))
    assert sorted(results) == [200, 400]
    assert scalar("SELECT auth_version FROM users") == 1
    assert scalar("SELECT count(*) FROM auth_mail_jobs WHERE job_type='password_changed'") == 1


def test_concurrent_login_cannot_refresh_old_credentials(api, mailbox, monkeypatch):
    password = register(api)
    token = send(api, mailbox)
    ready, proceed = Event(), Event()

    def pause_after_verification(*args):
        result = security.verify_password(*args)
        ready.set()
        assert proceed.wait(10)
        return result

    monkeypatch.setattr(auth, "verify_password", pause_after_verification)
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(login, api, password)
        try:
            assert ready.wait(10)
            assert submit(api, token).status_code == 200
        finally:
            proceed.set()
        assert api.get("/auth/me", headers=pending.result()).status_code == 401


def test_jwt_strict_types_expiry_and_missing_claims(api):
    register(api)
    future = int(time.time()) + 1800
    valid = {"sub": "1", "exp": future, "ver": 0}
    for field, invalid in [("sub", [None, 1, "١", "-1", "0", "9999999999999"]),
                           ("exp", [None, str(future), 0, False, float(future)]),
                           ("ver", [None, "0", -1, False, 0.0, 1])]:
        for item in invalid:
            claims = valid.copy()
            if item is None:
                del claims[field]
            else:
                claims[field] = item
            encoded = jwt.encode(claims, security.JWT_SECRET_KEY, algorithm="HS256")
            assert api.get("/auth/me", headers={"Authorization": "Bearer " + encoded}).status_code == 401


def test_ip_first_token_limits_and_untrusted_forwarding(api, monkeypatch):
    monkeypatch.setenv("RECOVERY_FORGOT_IP_LIMIT", "1")
    monkeypatch.setenv("RECOVERY_RESET_IP_LIMIT", "6")
    assert api.post(FORGOT, json={}).status_code == 422
    limited = api.post(FORGOT, headers={"X-Forwarded-For": "192.0.2.1"}, json={"email": EMAIL})
    assert limited.status_code == 429 and 1 <= int(limited.headers["Retry-After"]) <= 900
    value = secrets.token_urlsafe(32)
    assert submit(api, value, "x").status_code == 422
    for _ in range(4):
        assert submit(api, value).status_code == 400
    assert submit(api, value).status_code == 429
    limited = submit(api, secrets.token_urlsafe(32))
    assert limited.status_code == 429 and "retry-after" in limited.headers
    assert scalar("SELECT count(*) FROM auth_rate_limits WHERE scope='reset_token'") == 1


def test_concurrent_limits_cleanup_and_separation(api):
    execute("""INSERT INTO auth_rate_limits(scope,key_digest,window_start,expires_at)
               SELECT 'retired', sha256(int4send(n)), now()-interval '1 hour', now()-interval '1 minute'
               FROM generate_series(1,51) n""")
    limits = Limits.load()
    assert not take(engine, limits, "reset_ip", "loopback", 5, 15)
    assert scalar("SELECT count(*) FROM auth_rate_limits WHERE scope='retired'") == 1
    with ThreadPoolExecutor(max_workers=8) as pool:
        attempts = pool.map(lambda _: take(engine, limits, "forgot_ip", "loopback", 5, 15), range(10))
        assert sum(value == 0 for value in attempts) == 5
    assert scalar("SELECT count(DISTINCT key_digest) FROM auth_rate_limits") == 2


def test_interruption_lease_reclaim_and_stale_job(api, mailbox):
    register(api)
    token = send(api, mailbox)
    recovery.queue_request(engine, EMAIL, False)
    recovery.queue_request(engine, EMAIL, False)
    first = worker.claim(engine)
    second = worker.claim(engine)
    assert first[0] != second[0] and worker.claim(engine) is None
    execute("UPDATE auth_mail_jobs SET lease_expires_at=clock_timestamp() WHERE status='leased'")
    reclaimed = worker.claim(engine)
    assert reclaimed[0] == first[0] and reclaimed[1] != first[1]
    assert not worker.finish(engine, *first, 1, None)
    assert worker.prepare(engine, *first, MailSettings.load()) is None
    assert submit(api, token).status_code == 200
    assert worker.prepare(engine, *reclaimed, MailSettings.load()) is None
    assert worker.process_one(engine, MailSettings.load())
    assert scalar("SELECT count(*) FROM auth_mail_jobs WHERE status='suppressed'") == 2
    assert len(mailbox) == 1


@pytest.mark.parametrize("code,expected", [(421, "transient"), (550, "permanent"), (None, "ambiguous")])
def test_notification_failure_retry_backoff_and_privacy(api, mailbox, monkeypatch, caplog, code, expected):
    register(api)
    token = send(api, mailbox)
    changed = secrets.token_urlsafe()
    assert submit(api, token, changed).status_code == 200

    def failure(*args):
        if code:
            raise smtplib.SMTPDataError(code, changed.encode())
        raise TimeoutError(changed)

    monkeypatch.setattr(worker, "deliver", failure)
    settings = MailSettings.load()
    for attempt in range(1, 6):
        assert worker.process_one(engine, settings)
        with engine.connect() as db:
            row = db.execute(text("""SELECT status, failure_code, attempt_count,
                extract(epoch FROM scheduled_at-clock_timestamp()) AS delay
                FROM auth_mail_jobs WHERE job_type='password_changed'""")).one()
        assert row.failure_code == expected and row.attempt_count == attempt
        if code == 550 or attempt == 5:
            assert row.status == "failed"
            break
        assert row.status == "pending" and abs(float(row.delay) - 15 * 2 ** (attempt-1)) < 3
        assert not worker.process_one(engine, settings)
        execute("UPDATE auth_mail_jobs SET scheduled_at=clock_timestamp() WHERE status='pending'")
    assert not worker.process_one(engine, settings)
    assert not any(value in caplog.text for value in [changed, token, EMAIL])
    login(api, changed)


@pytest.mark.parametrize("notification", [False, True])
def test_demo_recipient_suppressed_before_issue_or_dispatch(api, mailbox, notification):
    from dataclasses import replace

    register(api)
    if notification:
        assert submit(api, send(api, mailbox)).status_code == 200
        mailbox.clear()
    else:
        assert api.post(FORGOT, json={"email": EMAIL}).status_code == 202
    settings = replace(MailSettings.load(), recipient="different@example.com")
    assert worker.process_one(engine, settings)
    assert not mailbox
    assert scalar("SELECT count(*) FROM auth_mail_jobs WHERE status='suppressed'") == 1
    assert scalar("SELECT count(*) FROM password_reset_tokens WHERE used_at IS NULL") == 0


def test_mail_and_key_configuration_fail_closed(monkeypatch):
    for key, value in [("SMTP_HOST", "smtp.gmail.com"), ("SMTP_PORT", "25"), ("SMTP_SECURITY", "starttls"),
                       ("PASSWORD_RESET_FRONTEND_ORIGIN", "http://remote.example.com"),
                       ("PASSWORD_RESET_FRONTEND_ORIGIN", "https://user@localhost"),
                       ("PASSWORD_RESET_FRONTEND_ORIGIN", "http://localhost/#fragment")]:
        with monkeypatch.context() as patch:
            patch.setenv(key, value)
            with pytest.raises(ValueError):
                MailSettings.load()
    monkeypatch.setenv("AUTH_RATE_LIMIT_KEY", os.environ["JWT_SECRET_KEY"])
    with pytest.raises(ValueError):
        Limits.load()


def test_expiration_is_rechecked_after_hashing(api, monkeypatch):
    register(api)
    token = secrets.token_urlsafe(32)
    with engine.begin() as db:
        db.execute(text("""
            INSERT INTO password_reset_tokens(user_id,token_digest,auth_version,expires_at)
            VALUES(1,:digest,0,clock_timestamp()+interval '1 second')
        """), dict(digest=hashlib.sha256(token.encode()).digest()))
    hashed = Event()

    def finish_after_expiry(password):
        result = security.hash_password(password)
        scalar("SELECT pg_sleep(greatest(0,extract(epoch FROM expires_at-clock_timestamp()))) FROM password_reset_tokens")
        hashed.set()
        return result

    monkeypatch.setattr(recovery, "hash_password", finish_after_expiry)
    assert submit(api, token).status_code == 400
    assert hashed.is_set()
    assert scalar("SELECT auth_version FROM users") == 0
    assert scalar("SELECT used_at IS NULL FROM password_reset_tokens")


def test_locked_job_is_skipped_and_last_interruption_is_terminal(api):
    register(api)
    recovery.queue_request(engine, EMAIL, False)
    recovery.queue_request(engine, EMAIL, False)
    with engine.begin() as db:
        db.execute(text("SELECT id FROM auth_mail_jobs WHERE id=1 FOR UPDATE"))
        assert worker.claim(engine)[0] == 2
    execute("UPDATE auth_mail_jobs SET attempt_count=4 WHERE id=1")
    job, lease = worker.claim(engine)
    assert job == 1
    execute("UPDATE auth_mail_jobs SET lease_expires_at=clock_timestamp() WHERE id=1")
    assert worker.claim(engine) is None
    assert scalar("SELECT status='failed' AND failure_code='ambiguous' FROM auth_mail_jobs WHERE id=1")
    assert not worker.finish(engine, job, lease, 5, None)


def test_ambiguous_delivery_reissues_and_reset_invalidates_both(api, monkeypatch):
    register(api)
    delivered = []

    def interrupted(settings, message):
        assert engine.pool.checkedout() == 0
        plain = message.get_body(preferencelist=("plain",)).get_content()
        delivered.append(re.search(r"#token=([A-Za-z0-9_-]{43})", plain)[1])
        if len(delivered) == 1:
            raise smtplib.SMTPServerDisconnected()

    monkeypatch.setattr(worker, "deliver", interrupted)
    recovery.queue_request(engine, EMAIL, False)
    assert worker.process_one(engine, MailSettings.load())
    execute("UPDATE auth_mail_jobs SET scheduled_at=clock_timestamp() WHERE status='pending'")
    assert worker.process_one(engine, MailSettings.load())
    assert scalar("SELECT status='sent' AND failure_code IS NULL FROM auth_mail_jobs")
    assert len(set(delivered)) == 2
    assert submit(api, delivered[0]).status_code == 200
    assert submit(api, delivered[1]).status_code == 400


def test_disabled_worker_suppresses_pending_resets(api, mailbox, monkeypatch):
    register(api)
    recovery.queue_request(engine, EMAIL, False)
    monkeypatch.delenv("PASSWORD_RECOVERY_ENABLED")
    assert worker.process_one(engine, MailSettings.load())
    assert not mailbox
    assert scalar("SELECT status='suppressed' FROM auth_mail_jobs")
    assert scalar("SELECT count(*) FROM password_reset_tokens") == 0
