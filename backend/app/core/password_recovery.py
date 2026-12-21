import hashlib
import secrets

from sqlalchemy import Connection, Engine, text

from app.core.security import hash_password


def queue_request(engine: Engine, email: str, suppressed: bool) -> None:
    # Every address takes the same query path, including a terminal row for suppressed work.
    with engine.begin() as conn:
        conn.execute(text("""
            INSERT INTO auth_mail_jobs (job_type, user_id, auth_version, status, completed_at)
            SELECT 'password_reset', u.id, u.auth_version,
                   CASE WHEN u.id IS NULL THEN 'suppressed' ELSE 'pending' END,
                   CASE WHEN u.id IS NULL THEN now() END
            FROM (VALUES (1)) AS request(n)
            LEFT JOIN users u ON u.email = :email AND NOT :suppressed
        """), {"email": email, "suppressed": suppressed})


def issue_token(conn: Connection, user_id: int, version: int) -> str:
    """The caller holds the user lock and has verified the job lease."""
    token = secrets.token_urlsafe(32)
    conn.execute(text("""
        INSERT INTO password_reset_tokens (user_id, token_digest, auth_version, issued_at, expires_at)
        VALUES (:uid, :digest, :version, statement_timestamp(), statement_timestamp() + interval '15 minutes')
    """), dict(uid=user_id, digest=hashlib.sha256(token.encode()).digest(), version=version))
    return token


def replace_password(engine: Engine, token: str, password: str) -> bool:
    digest = hashlib.sha256(token.encode()).digest()
    with engine.connect() as conn:
        user_id = conn.scalar(text("""
            SELECT t.user_id FROM password_reset_tokens t JOIN users u ON u.id=t.user_id
            WHERE token_digest=:digest AND t.auth_version=u.auth_version
              AND used_at IS NULL AND revoked_at IS NULL AND expires_at > clock_timestamp()
        """), {"digest": digest})
    if user_id is None:
        return False

    # Hash outside the transaction. A competing reset or expiry is still checked after locking.
    password_hash = hash_password(password)
    with engine.begin() as conn:
        version = conn.scalar(text("SELECT auth_version FROM users WHERE id=:uid FOR UPDATE"), {"uid": user_id})
        if version is None:
            return False
        consumed = conn.scalar(text("""
            WITH instant AS MATERIALIZED (SELECT clock_timestamp() AS ts)
            UPDATE password_reset_tokens SET used_at = instant.ts FROM instant
            WHERE user_id=:uid AND token_digest=:digest AND auth_version=:version
              AND used_at IS NULL AND revoked_at IS NULL
              AND issued_at <= instant.ts AND expires_at > instant.ts
            RETURNING used_at
        """), dict(uid=user_id, digest=digest, version=version))
        if consumed is None:
            return False
        next_version = conn.execute(text("""
            UPDATE users SET hashed_password=:password_hash, auth_version=auth_version+1
            WHERE id=:uid RETURNING auth_version
        """), dict(uid=user_id, password_hash=password_hash)).scalar_one()
        conn.execute(text("""
            UPDATE password_reset_tokens SET revoked_at=:changed
            WHERE user_id=:uid AND used_at IS NULL AND revoked_at IS NULL
        """), dict(uid=user_id, changed=consumed))
        conn.execute(text("""
            INSERT INTO auth_mail_jobs (job_type, user_id, auth_version, scheduled_at, created_at)
            VALUES ('password_changed', :uid, :version, :changed, :changed)
        """), dict(uid=user_id, version=next_version, changed=consumed))
    return True
