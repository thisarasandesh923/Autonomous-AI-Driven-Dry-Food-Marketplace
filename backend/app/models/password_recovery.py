from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger, CheckConstraint, DateTime, ForeignKey, Identity, Index, Integer,
    LargeBinary, String, UniqueConstraint, Uuid, func, text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.user import Base


class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"
    __table_args__ = (
        UniqueConstraint("token_digest", name="uq_password_reset_tokens_digest"),
        CheckConstraint("length(token_digest) = 32", name="ck_password_reset_tokens_digest_length"),
        CheckConstraint("auth_version >= 0", name="ck_password_reset_tokens_auth_version"),
        CheckConstraint(
            "expires_at > issued_at AND expires_at <= issued_at + INTERVAL '15 minutes'",
            name="ck_password_reset_tokens_expiration",
        ).ddl_if(dialect="postgresql"),
        CheckConstraint(
            "used_at IS NULL OR (used_at >= issued_at AND used_at < expires_at)",
            name="ck_password_reset_tokens_used_at",
        ),
        CheckConstraint("revoked_at IS NULL OR revoked_at >= issued_at", name="ck_password_reset_tokens_revoked_at"),
        CheckConstraint("used_at IS NULL OR revoked_at IS NULL", name="ck_password_reset_tokens_single_outcome"),
        Index("ix_password_reset_tokens_user_version", "user_id", "auth_version"),
        Index("ix_password_reset_tokens_expires_at", "expires_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer(), "sqlite"), Identity(), primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", name="fk_password_reset_tokens_user", ondelete="CASCADE"),
    )
    token_digest: Mapped[bytes] = mapped_column(LargeBinary)
    auth_version: Mapped[int] = mapped_column(Integer)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AuthRateLimit(Base):
    __tablename__ = "auth_rate_limits"
    __table_args__ = (
        CheckConstraint("length(trim(scope)) > 0", name="ck_auth_rate_limits_scope"),
        CheckConstraint("length(key_digest) = 32", name="ck_auth_rate_limits_digest_length"),
        CheckConstraint("attempt_count >= 0", name="ck_auth_rate_limits_attempt_count"),
        CheckConstraint("expires_at > window_start", name="ck_auth_rate_limits_expiration"),
        Index("ix_auth_rate_limits_expires_at", "expires_at"),
    )

    scope: Mapped[str] = mapped_column(String(50), primary_key=True)
    key_digest: Mapped[bytes] = mapped_column(LargeBinary, primary_key=True)
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    attempt_count: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class AuthMailJob(Base):
    __tablename__ = "auth_mail_jobs"
    __table_args__ = (
        CheckConstraint("job_type IN ('password_reset', 'password_changed')", name="ck_auth_mail_jobs_type"),
        CheckConstraint(
            "status IN ('pending', 'leased', 'sent', 'failed', 'suppressed')", name="ck_auth_mail_jobs_status",
        ),
        CheckConstraint(
            "(user_id IS NULL AND auth_version IS NULL AND status = 'suppressed') "
            "OR (user_id IS NOT NULL AND auth_version IS NOT NULL AND auth_version >= 0)",
            name="ck_auth_mail_jobs_user_version",
        ),
        CheckConstraint(
            "attempt_count BETWEEN 0 AND 5 AND (status <> 'pending' OR attempt_count < 5) "
            "AND (status NOT IN ('leased', 'sent') OR attempt_count > 0)",
            name="ck_auth_mail_jobs_attempt_count",
        ),
        CheckConstraint("scheduled_at >= created_at", name="ck_auth_mail_jobs_schedule"),
        CheckConstraint(
            "(status = 'leased' AND lease_owner IS NOT NULL AND lease_expires_at IS NOT NULL "
            "AND lease_expires_at > scheduled_at) "
            "OR (status <> 'leased' AND lease_owner IS NULL AND lease_expires_at IS NULL)",
            name="ck_auth_mail_jobs_lease",
        ),
        CheckConstraint(
            "(status IN ('sent', 'failed', 'suppressed') AND completed_at IS NOT NULL AND completed_at >= created_at) "
            "OR (status IN ('pending', 'leased') AND completed_at IS NULL)",
            name="ck_auth_mail_jobs_completion",
        ),
        CheckConstraint(
            "(failure_code IS NULL OR failure_code IN ('transient', 'permanent', 'ambiguous', 'expired')) "
            "AND (status <> 'failed' OR failure_code IS NOT NULL) "
            "AND (status <> 'sent' OR (failure_code IS NULL AND completed_at >= scheduled_at))",
            name="ck_auth_mail_jobs_failure_code",
        ),
        Index("ix_auth_mail_jobs_user_id", "user_id"),
        Index("ix_auth_mail_jobs_ready", "scheduled_at", "id", postgresql_where=text("status = 'pending'")),
        Index(
            "ix_auth_mail_jobs_expired_lease", "lease_expires_at", "id",
            postgresql_where=text("status = 'leased'"),
        ),
        Index("ix_auth_mail_jobs_completed_at", "completed_at", postgresql_where=text("completed_at IS NOT NULL")),
    )

    id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer(), "sqlite"), Identity(), primary_key=True)
    job_type: Mapped[str] = mapped_column(String(24))
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", name="fk_auth_mail_jobs_user", ondelete="CASCADE"),
    )
    auth_version: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16), server_default=text("'pending'"))
    attempt_count: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    lease_owner: Mapped[UUID | None] = mapped_column(Uuid)
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failure_code: Mapped[str | None] = mapped_column(String(16))
