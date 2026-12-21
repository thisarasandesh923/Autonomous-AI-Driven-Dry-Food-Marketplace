"""Run with python -m app.core.recovery_mail_worker. Ctrl+C stops this process."""
import logging
import smtplib
import ssl
import time
from uuid import UUID, uuid4

from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.password_recovery import issue_token
from app.core.recovery_config import MailSettings, enabled
from app.core.recovery_mail import build_message, deliver
from app.db.database import engine

logger = logging.getLogger(__name__)
MAX_ATTEMPTS = 5


def claim(db: Engine) -> tuple[int, UUID] | None:
    lease = uuid4()
    with db.begin() as conn:
        row = conn.execute(text("""
            SELECT id, attempt_count FROM auth_mail_jobs
            WHERE (status='pending' AND scheduled_at <= statement_timestamp())
               OR (status='leased' AND lease_expires_at <= statement_timestamp())
            ORDER BY scheduled_at, id LIMIT 1 FOR UPDATE SKIP LOCKED
        """)).first()
        if row is None:
            return None
        if row.attempt_count >= MAX_ATTEMPTS:
            conn.execute(text("""
                UPDATE auth_mail_jobs SET status='failed', failure_code='ambiguous',
                    lease_owner=NULL, lease_expires_at=NULL, completed_at=clock_timestamp()
                WHERE id=:id
            """), {"id": row.id})
            return None
        conn.execute(text("""
            UPDATE auth_mail_jobs SET status='leased', lease_owner=:lease, attempt_count=attempt_count+1,
                lease_expires_at=clock_timestamp() + interval '3 minutes' WHERE id=:id
        """), dict(id=row.id, lease=lease))
    return row.id, lease


def prepare(db: Engine, job_id: int, lease: UUID, settings: MailSettings):
    with db.begin() as conn:
        user = conn.execute(text("""
            SELECT id, name, email, auth_version FROM users WHERE id = (
                SELECT user_id FROM auth_mail_jobs WHERE id=:job AND lease_owner=:lease
            ) FOR UPDATE
        """), dict(job=job_id, lease=lease)).first()
        if user is None:
            return None
        job = conn.execute(text("""
            SELECT job_type, auth_version, created_at, attempt_count FROM auth_mail_jobs
            WHERE id=:job AND user_id=:uid AND status='leased' AND lease_owner=:lease
              AND lease_expires_at > clock_timestamp() FOR UPDATE
        """), dict(job=job_id, uid=user.id, lease=lease)).first()
        if job is None:
            return None
        token = None
        reset = job.job_type == "password_reset"
        if ((settings.recipient is not None and user.email != settings.recipient)
                or (reset and (job.auth_version != user.auth_version or not enabled("PASSWORD_RECOVERY_ENABLED")))):
            conn.execute(text("""
                UPDATE auth_mail_jobs SET status='suppressed', completed_at=clock_timestamp(),
                    lease_owner=NULL, lease_expires_at=NULL WHERE id=:job
            """), {"job": job_id})
            return None
        if reset:
            token = issue_token(conn, user.id, user.auth_version)
        return build_message(settings, user.email, user.name, job.created_at, token), job.attempt_count


def finish(db: Engine, job_id: int, lease: UUID, attempts: int, failure: str | None) -> bool:
    if failure is None:
        status = "sent"
    elif failure == "permanent" or attempts >= MAX_ATTEMPTS:
        status = "failed"
    else:
        status = "pending"
    delay = min(300, 15 * 2 ** (attempts - 1))
    with db.begin() as conn:
        result = conn.execute(text("""
            UPDATE auth_mail_jobs SET status=:status, failure_code=:failure,
              lease_owner=NULL, lease_expires_at=NULL,
              scheduled_at=CASE WHEN :retry THEN clock_timestamp() + make_interval(secs => :delay)
                                ELSE scheduled_at END,
              completed_at=CASE WHEN :retry THEN NULL ELSE clock_timestamp() END
            WHERE id=:job AND status='leased' AND lease_owner=:lease AND lease_expires_at > clock_timestamp()
        """), dict(status=status, failure=failure, retry=status == "pending", delay=delay, job=job_id, lease=lease))
        return result.rowcount == 1


def process_one(db: Engine, settings: MailSettings) -> bool:
    owned = claim(db)
    if owned is None:
        return False
    prepared = prepare(db, *owned, settings)
    if prepared is None:
        return True
    message, attempts = prepared
    failure = None
    try:
        deliver(settings, message)
    except smtplib.SMTPRecipientsRefused as error:
        failure = "transient" if any(code < 500 for code, _ in error.recipients.values()) else "permanent"
    except smtplib.SMTPResponseException as error:
        failure = "transient" if error.smtp_code < 500 else "permanent"
    except (ssl.SSLCertVerificationError, smtplib.SMTPNotSupportedError, ValueError):
        failure = "permanent"
    except (OSError, smtplib.SMTPException):
        failure = "ambiguous"
    if failure:
        logger.warning("Recovery delivery failure (%s)", failure)
    finish(db, *owned, attempts, failure)
    return True


def main():
    if not enabled("RECOVERY_WORKER_ENABLED"):
        raise SystemExit("Recovery worker is disabled.")
    try:
        settings = MailSettings.load()
    except ValueError:
        raise SystemExit("Invalid mail settings.") from None
    print("DryLeaf mail worker ready. Press Ctrl+C to stop.", flush=True)
    try:
        while True:
            try:
                if not process_one(engine, settings):
                    time.sleep(1)
            except SQLAlchemyError:
                logger.error("Recovery queue unavailable. Retrying in 5 seconds.")
                time.sleep(5)
    except KeyboardInterrupt:
        engine.dispose()


if __name__ == "__main__":
    main()
