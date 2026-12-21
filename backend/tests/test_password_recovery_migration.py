"""Exercise migration 004 only against the guarded recovery test database."""
import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from psycopg import errors, sql
from sqlalchemy.dialects.postgresql import dialect
from sqlalchemy.schema import CreateIndex, CreateTable

from scripts import password_recovery as recovery

pytestmark = pytest.mark.skipif(
    os.environ.get("DRYLEAF_RECOVERY_PG_TESTS") != "1",
    reason="Requires the isolated password recovery PostgreSQL test runner",
)
NOW = datetime(2025, 1, 1, tzinfo=timezone.utc)
FOREVER = NOW + timedelta(minutes=30)
TOKEN_END = NOW + timedelta(minutes=15)
APP_ROLE = recovery.app_role("test")


@pytest.fixture(scope="module")
def target():
    state = recovery.load_state()
    recovery.require(state["ports"]["pg"] == 55433, "Recovery tests are authorized only on port 55433.")
    docker = recovery.Docker()
    resources = docker.resources(state, running=True)
    identity = docker.system_identifier(resources)
    password = recovery.file_text("bootstrap.secret").strip()
    with recovery.open_admin(state, identity, password, "test", read_only=True) as conn:
        recovery.verify_migrated(conn, "test", require_stage04_empty=True)
    yield state, identity, password
    with recovery.open_admin(state, identity, password, "test", read_only=True) as conn:
        recovery.verify_migrated(conn, "test", require_stage04_empty=True)
        assert conn.execute(
            "SELECT count(*) FROM pg_namespace WHERE starts_with(nspname, 'recovery004_test_')",
        ).fetchone() == (0,)


@contextmanager
def scratch_schema(target):
    state, identity, password = target
    schema = f"recovery004_test_{uuid4().hex}"
    schema_id = sql.Identifier(schema)
    with recovery.open_admin(state, identity, password, "test") as conn:
        conn.execute("SET lock_timeout = '5s'")
        conn.execute("SET statement_timeout = '30s'")
        conn.execute(sql.SQL("CREATE SCHEMA {}").format(schema_id))
        try:
            conn.execute(sql.SQL("SET search_path TO {}").format(schema_id))
            yield conn, schema
        finally:
            conn.execute("RESET search_path")
            conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(schema_id))


def apply(conn, files):
    for filename in files:
        conn.execute((recovery.BACKEND / "migrations" / filename).read_text(encoding="utf-8"))


def bootstrap(conn, *, legacy=False, recovery_migration=True):
    conn.execute(str(CreateTable(recovery.User.__table__).compile(dialect=dialect())))
    if legacy:
        conn.execute("ALTER TABLE users DROP COLUMN auth_version")
    apply(conn, recovery.MIGRATIONS if recovery_migration else recovery.MIGRATIONS[:-1])


@pytest.fixture(scope="module")
def migrated(target):
    with scratch_schema(target) as (conn, schema):
        with conn.transaction():
            bootstrap(conn)
            conn.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(
                sql.Identifier(schema), sql.Identifier(APP_ROLE),
            ))
            recovery.grant_recovery_permissions(conn, APP_ROLE, schema)
        yield conn, schema


@pytest.fixture
def db(migrated):
    conn, _ = migrated
    with conn.transaction(force_rollback=True):
        yield conn


def insert_user(conn, *, auth_version=None):
    values = ("Fixture", "fixture@example.com", "fixture-placeholder", "buyer")
    columns = "name,email,hashed_password,role"
    parameters = "%s,%s,%s,%s"
    if auth_version is not None:
        columns += ",auth_version"
        parameters += ",%s"
        values += (auth_version,)
    return conn.execute(f"INSERT INTO users ({columns}) VALUES ({parameters}) RETURNING id", values).fetchone()[0]


def prior_users(conn):
    return conn.execute("SELECT id,name,email,hashed_password,role FROM users ORDER BY id").fetchall()


def token(conn, user_id, **changes):
    fields = dict(
        user_id=user_id, token_digest=bytes(32), auth_version=0, issued_at=NOW,
        expires_at=TOKEN_END, used_at=None, revoked_at=None,
    )
    fields.update(changes)
    return insert_row(conn, "password_reset_tokens", fields, "id")


def rate(conn, **changes):
    fields = dict(scope="forgot_ip", key_digest=bytes(32), window_start=NOW, expires_at=FOREVER, attempt_count=1)
    fields.update(changes)
    return insert_row(conn, "auth_rate_limits", fields, "attempt_count")


def mail(conn, user_id, **changes):
    fields = dict(
        job_type="password_reset", user_id=user_id, auth_version=0, status="pending", attempt_count=0,
        scheduled_at=NOW, lease_owner=None, lease_expires_at=None, created_at=NOW, completed_at=None,
        failure_code=None,
    )
    fields.update(changes)
    return insert_row(conn, "auth_mail_jobs", fields, "id")


def insert_row(conn, table, fields, return_column):
    query = sql.SQL("INSERT INTO {} ({}) VALUES ({}) RETURNING {}").format(
        sql.Identifier(table), sql.SQL(", ").join(map(sql.Identifier, fields)),
        sql.SQL(", ").join([sql.Placeholder()] * len(fields)), sql.Identifier(return_column),
    )
    return conn.execute(query, tuple(fields.values())).fetchone()[0]


def test_fresh_install_from_current_user_model(target):
    with scratch_schema(target) as (conn, schema), conn.transaction():
        bootstrap(conn)
        snapshot = recovery.schema_snapshot(conn, schema)
        recovery.baseline(snapshot)
        assert recovery.recovery_installed(snapshot)
        assert conn.execute("SELECT count(*) FROM users").fetchone() == (0,)


def test_upgrade_preserves_all_user_values_and_initializes_version(target):
    with scratch_schema(target) as (conn, schema):
        with conn.transaction():
            bootstrap(conn, legacy=True, recovery_migration=False)
            insert_user(conn)
        before = prior_users(conn)
        baseline = recovery.baseline(recovery.schema_snapshot(conn, schema))
        with conn.transaction():
            apply(conn, recovery.MIGRATIONS[-1:])
        assert prior_users(conn) == before
        assert conn.execute("SELECT auth_version FROM users").fetchall() == [(0,)]
        assert recovery.baseline(recovery.schema_snapshot(conn, schema)) == baseline


def test_negative_user_and_token_versions_are_rejected(db):
    with pytest.raises(errors.CheckViolation, match="ck_users_auth_version_nonnegative"), db.transaction():
        insert_user(db, auth_version=-1)
    user_id = insert_user(db)
    with pytest.raises(errors.CheckViolation, match="ck_password_reset_tokens_auth_version"), db.transaction():
        token(db, user_id, auth_version=-1)


def test_token_digest_is_unique(db):
    user_id = insert_user(db)
    token(db, user_id)
    with pytest.raises(errors.UniqueViolation, match="uq_password_reset_tokens_digest"), db.transaction():
        token(db, user_id)


@pytest.mark.parametrize("size", [0, 31, 33])
def test_token_digest_must_be_32_bytes(db, size):
    user_id = insert_user(db)
    with pytest.raises(errors.CheckViolation, match="ck_password_reset_tokens_digest_length"), db.transaction():
        token(db, user_id, token_digest=bytes(size))


@pytest.mark.parametrize("expires_at", [NOW - timedelta(seconds=1), NOW, TOKEN_END + timedelta(seconds=1)])
def test_token_expiration_is_positive_and_at_most_15_minutes(db, expires_at):
    user_id = insert_user(db)
    with pytest.raises(errors.CheckViolation, match="ck_password_reset_tokens_expiration"), db.transaction():
        token(db, user_id, expires_at=expires_at)


@pytest.mark.parametrize("insert", [token, mail])
def test_recovery_user_foreign_keys(db, insert):
    with pytest.raises(errors.ForeignKeyViolation), db.transaction():
        insert(db, -1)


@pytest.mark.parametrize(("changes", "constraint"), [
    ({"used_at": NOW - timedelta(seconds=1)}, "used_at"),
    ({"used_at": TOKEN_END}, "used_at"),
    ({"revoked_at": NOW - timedelta(seconds=1)}, "revoked_at"),
    ({"used_at": NOW, "revoked_at": NOW}, "single_outcome"),
])
def test_token_lifecycle(db, changes, constraint):
    user_id = insert_user(db)
    with pytest.raises(errors.CheckViolation, match=f"ck_password_reset_tokens_{constraint}"), db.transaction():
        token(db, user_id, **changes)


def test_rate_limit_composite_key(db):
    rate(db)
    rate(db, scope="reset_ip")
    rate(db, key_digest=bytes([1]) * 32)
    rate(db, window_start=NOW + timedelta(minutes=1))
    with pytest.raises(errors.UniqueViolation, match="auth_rate_limits_pkey"), db.transaction():
        rate(db)


@pytest.mark.parametrize(("changes", "constraint"), [
    ({"attempt_count": -1}, "attempt_count"),
    ({"key_digest": bytes(31)}, "digest_length"),
    ({"expires_at": NOW}, "expiration"),
    ({"scope": "   "}, "scope"),
])
def test_rate_limit_constraints(db, changes, constraint):
    with pytest.raises(errors.CheckViolation, match=f"ck_auth_rate_limits_{constraint}"), db.transaction():
        rate(db, **changes)


def test_concurrent_rate_limit_updates(target, migrated):
    state, identity, _ = target
    conn, schema = migrated
    key = uuid4().bytes + uuid4().bytes
    table = sql.Identifier(schema, "auth_rate_limits")
    update = sql.SQL("""
        INSERT INTO {} AS bucket (scope,key_digest,window_start,expires_at,attempt_count)
        VALUES ('reset_ip', %s, %s, %s, 1)
        ON CONFLICT (scope,key_digest,window_start)
        DO UPDATE SET attempt_count = bucket.attempt_count + 1
        RETURNING attempt_count
    """).format(table)

    def increment(_):
        with recovery.open_app(state, identity, "test") as app:
            app.execute("SET statement_timeout = '10s'")
            return app.execute(update, (key, NOW, FOREVER)).fetchone()[0]

    try:
        with ThreadPoolExecutor(max_workers=6) as pool:
            assert sorted(pool.map(increment, range(18))) == list(range(1, 19))
        assert conn.execute(sql.SQL(
            "SELECT attempt_count FROM {} WHERE key_digest = %s",
        ).format(table), (key,)).fetchone() == (18,)
    finally:
        conn.execute(sql.SQL("DELETE FROM {} WHERE key_digest = %s").format(table), (key,))


@pytest.mark.parametrize(("changes", "constraint"), [
    ({"status": "unexpected"}, "(status|completion)"),
    ({"job_type": "other"}, "type"),
    ({"auth_version": -1}, "user_version"),
    ({"attempt_count": -1}, "attempt_count"),
    ({"attempt_count": 5}, "attempt_count"),
    ({"scheduled_at": NOW - timedelta(seconds=1)}, "schedule"),
    ({"lease_owner": uuid4()}, "lease"),
    ({"status": "leased", "attempt_count": 1, "lease_owner": uuid4()}, "lease"),
    ({"status": "leased", "attempt_count": 1, "lease_owner": uuid4(), "lease_expires_at": NOW}, "lease"),
    ({"completed_at": NOW}, "completion"),
    ({"status": "failed", "completed_at": NOW}, "failure_code"),
    ({"failure_code": "unclassified"}, "failure_code"),
])
def test_mail_job_constraints(db, changes, constraint):
    user_id = insert_user(db)
    with pytest.raises(errors.CheckViolation, match=f"ck_auth_mail_jobs_{constraint}"), db.transaction():
        mail(db, user_id, **changes)


def test_mail_job_types_and_valid_lease_states(db):
    user_id = insert_user(db)
    reset = mail(db, user_id)
    change = mail(db, user_id, job_type="password_changed")
    suppressed = mail(db, None, auth_version=None, status="suppressed", completed_at=NOW)
    db.execute("""
        UPDATE auth_mail_jobs SET status='leased', attempt_count=1, lease_owner=%s, lease_expires_at=%s WHERE id=%s
    """, (uuid4(), TOKEN_END, reset))
    db.execute("""
        UPDATE auth_mail_jobs SET status='sent', lease_owner=NULL, lease_expires_at=NULL, completed_at=%s WHERE id=%s
    """, (NOW, reset))
    for job_id, status in ((reset, "sent"), (change, "pending"), (suppressed, "suppressed")):
        assert db.execute("SELECT status FROM auth_mail_jobs WHERE id=%s", (job_id,)).fetchone() == (status,)


def test_migration_rerun_fails_without_changing_schema(target, migrated):
    _, schema = migrated
    state, identity, password = target
    with recovery.open_admin(state, identity, password, "test") as conn:
        conn.execute(sql.SQL("SET search_path TO {}").format(sql.Identifier(schema)))
        before = recovery.schema_snapshot(conn, schema)
        with pytest.raises(errors.DuplicateTable), conn.transaction():
            apply(conn, recovery.MIGRATIONS[-1:])
        assert recovery.schema_snapshot(conn, schema) == before


def test_migration_rolls_back_all_ddl_when_later_statement_fails(target):
    with scratch_schema(target) as (conn, schema):
        with conn.transaction():
            bootstrap(conn, legacy=True, recovery_migration=False)
            insert_user(conn)
        before = recovery.schema_snapshot(conn, schema), prior_users(conn)
        with pytest.raises(errors.DivisionByZero), conn.transaction():
            apply(conn, recovery.MIGRATIONS[-1:])
            conn.execute("SELECT 1 / 0")
        assert (recovery.schema_snapshot(conn, schema), prior_users(conn)) == before


def test_postgres_orm_and_sql_migration_definitions_match(target, migrated):
    migrated_conn, migrated_schema = migrated
    with scratch_schema(target) as (conn, schema), conn.transaction():
        tables = [recovery.User.__table__, *(model.__table__ for model in recovery.RECOVERY_MODELS)]
        pg = dialect()
        for table in tables:
            conn.execute(str(CreateTable(table).compile(dialect=pg)))
            for index in table.indexes:
                conn.execute(str(CreateIndex(index).compile(dialect=pg)))
        names = {table.name for table in tables}

        def normalize(connection, namespace):
            return [
                [tuple(value.replace(f"{namespace}.", "") if isinstance(value, str) else value for value in row)
                 for row in rows if row[0] in names]
                for rows in recovery.schema_snapshot(connection, namespace)
            ]

        assert normalize(conn, schema) == normalize(migrated_conn, migrated_schema)


def test_application_role_can_insert_with_identity_but_cannot_change_ownership_or_tokens(target, migrated):
    state, identity, _ = target
    conn, schema = migrated
    table = sql.Identifier(schema, "auth_mail_jobs")
    with recovery.open_app(state, identity, "test") as app, app.transaction(force_rollback=True):
        row = app.execute(sql.SQL(
            "INSERT INTO {} (job_type,status,completed_at) VALUES ('password_reset','suppressed',now()) RETURNING id",
        ).format(table)).fetchone()
        assert row[0] > 0
        with pytest.raises(errors.InsufficientPrivilege), app.transaction():
            app.execute(sql.SQL("UPDATE {} SET auth_version = 0 WHERE id = %s").format(table), row)
        with pytest.raises(errors.InsufficientPrivilege), app.transaction():
            app.execute(sql.SQL("SELECT nextval({})").format(sql.Literal(f"{schema}.auth_mail_jobs_id_seq")))
        with pytest.raises(errors.InsufficientPrivilege), app.transaction():
            app.execute(sql.SQL("UPDATE {} SET token_digest = %s").format(
                sql.Identifier(schema, "password_reset_tokens"),
            ), (bytes(32),))
    assert conn.execute(sql.SQL("SELECT count(*) FROM {}").format(table)).fetchone() == (0,)
