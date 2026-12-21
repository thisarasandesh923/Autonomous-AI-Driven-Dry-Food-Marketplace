"""Move just the current browser fixture's expiration into the past, without a test API."""
import os
import re
import sys
from pathlib import Path

from psycopg import sql

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import password_recovery as setup
from scripts.recovery_runtime import application_connection


def expire(email: str):
    schema = os.environ["DRYLEAF_RECOVERY_SCHEMA"]
    setup.require(os.getenv("DRYLEAF_RECOVERY_MODE") == "test"
                  and re.fullmatch(r"expire-[a-f0-9]{32}@example\.com", email), "Test fixtures only.")
    with application_connection(schema):
        pass  # Verify target, app role and disposable search path before opening the owner connection.
    with setup.open_admin(setup.load_state(), os.environ["DRYLEAF_RECOVERY_SYSTEM"],
                          setup.file_text("bootstrap.secret").strip(), "test") as db, db.transaction():
        db.execute(sql.SQL("SET LOCAL ROLE {}").format(sql.Identifier(setup.owner("test"))))
        db.execute(sql.SQL("SET LOCAL search_path TO {}").format(sql.Identifier(schema)))
        changed = db.execute("""
            UPDATE password_reset_tokens SET issued_at=now()-interval '16 minutes', expires_at=now()-interval '1 minute'
            WHERE user_id=(SELECT id FROM users WHERE email=%s) AND used_at IS NULL AND revoked_at IS NULL
        """, (email,))
        setup.require(changed.rowcount == 1, "Expected one active synthetic reset link.")


if __name__ == "__main__":
    expire(sys.argv[1])
