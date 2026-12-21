"""Fixed, database-clock windows shared by all API processes."""
import hmac
from math import ceil

from sqlalchemy import Engine, text

from app.core.recovery_config import Limits


def take(engine: Engine, limits: Limits, scope: str, value: str, maximum: int, minutes: int) -> int:
    """Commit the attempt independently. Return zero or seconds until the next window."""
    digest = hmac.digest(limits.key, f"{scope}\0{value}".encode(), "sha256")
    with engine.begin() as conn:
        count, remaining = conn.execute(text("""
            WITH bucket AS (
                SELECT date_bin(make_interval(mins => :minutes), statement_timestamp(),
                                timestamptz '2000-01-01 00:00:00+00') AS start
            )
            INSERT INTO auth_rate_limits AS counts
                (scope, key_digest, window_start, expires_at, attempt_count)
            SELECT :scope, :digest, start, start + make_interval(mins => :minutes), 1 FROM bucket
            ON CONFLICT (scope, key_digest, window_start) DO UPDATE
                SET attempt_count = least(counts.attempt_count, :maximum) + 1
            RETURNING attempt_count, extract(epoch FROM expires_at - statement_timestamp())
        """), dict(minutes=minutes, scope=scope, digest=digest, maximum=maximum)).one()
        conn.execute(text("""
            DELETE FROM auth_rate_limits WHERE (scope, key_digest, window_start) IN (
                SELECT scope, key_digest, window_start FROM auth_rate_limits
                WHERE expires_at <= statement_timestamp() ORDER BY expires_at
                LIMIT 50 FOR UPDATE SKIP LOCKED
            )
        """))
    return max(1, ceil(remaining)) if count > maximum else 0
