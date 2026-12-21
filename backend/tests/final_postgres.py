"""Connection and migration guards for the approved, disposable cluster."""

from contextlib import contextmanager
from functools import lru_cache
import os
from pathlib import Path
import re
import subprocess
from uuid import uuid4

import psycopg
from psycopg import sql
from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import dialect
from sqlalchemy.schema import CreateTable

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND / ".venv" / "dryleaf-final-integration-pg17"
APPROVED_ROOT = Path(r"E:\Sprint_2\DryLeaf-Seller\backend\.venv\dryleaf-final-integration-pg17")
CLUSTER = ROOT / "data"
BIN = Path("D:/postgresql/bin")
HOST, PORT, VERSION = "127.0.0.1", 55433, "170011"
APPROVED_SYSTEM_IDENTIFIER = "7717692804364915296"
DATABASE = "dryleaf_sprint2_integration"
APP_ROLE = "dryleaf_integration_local"
ADMIN_ROLE = "dryleaf_integration_admin"
MIGRATIONS = (
    "001_create_products_and_cart_items.sql",
    "002_add_product_availability.sql",
    "003_create_orders_and_fulfillments.sql",
    "004_add_password_recovery.sql",
)


def selected_target():
    target = os.environ.get("DRYLEAF_PG_TARGET", "native")
    if target not in {"native", "docker", "ci", "recovery"}:
        raise RuntimeError("Unsupported DRYLEAF_PG_TARGET")
    return target


def clear_pg_environment():
    if selected_target() == "ci":
        from tests.ci_postgres_target import runner_context

        runner_context()  # CI rejects overrides before any caller can discard them.
        return
    for key in list(os.environ):
        if key.upper().startswith("PG"):
            del os.environ[key]


def cluster_identifier():
    if selected_target() == "ci":
        from tests.ci_postgres_target import approved_service

        return approved_service().system
    if selected_target() == "docker":
        from tests.docker_postgres_target import cluster_identifier as docker_identifier

        return docker_identifier()
    return native_identifier()


@lru_cache(maxsize=1)
def native_identifier():
    if ROOT != APPROVED_ROOT or not CLUSTER.is_dir() or CLUSTER.resolve() != CLUSTER:
        raise RuntimeError("The approved Final Integration cluster is unavailable")
    result = subprocess.check_output([str(BIN / "pg_controldata.exe"), str(CLUSTER)], text=True)
    match = re.search(r"^Database system identifier:\s+(\d+)\s*$", result, re.MULTILINE)
    if not match or match[1] != APPROVED_SYSTEM_IDENTIFIER:
        raise RuntimeError("The offline PostgreSQL system identifier does not match the approved cluster")
    return match[1]


def verify(connection, database, role, expected_identifier):
    info = connection.info
    if (info.host, info.hostaddr, info.port, info.dbname, info.user) != (HOST, HOST, PORT, database, role):
        raise RuntimeError("Refusing unexpected PostgreSQL connection parameters")
    identity = connection.execute(
        "SELECT pg_catalog.current_database(), current_user, "
        "pg_catalog.host(pg_catalog.inet_server_addr()), pg_catalog.inet_server_port(), "
        "pg_catalog.current_setting('data_directory'), pg_catalog.current_setting('server_version_num'), "
        "pg_catalog.current_setting('listen_addresses'), "
        "(pg_catalog.pg_control_system()).system_identifier::text"
    ).fetchone()
    if (
        not identity
        or identity[:4] != (database, role, HOST, PORT)
        or Path(identity[4]).resolve() != CLUSTER
        or identity[5:] != (VERSION, HOST, expected_identifier)
    ):
        raise RuntimeError("Refusing unexpected PostgreSQL server identity")


def credential(name):
    if selected_target() == "recovery":
        if name != "jwt.secret":
            raise RuntimeError("Only the isolated test signing key is available.")
        from scripts.recovery_runtime import test_signing_key

        return test_signing_key()
    if selected_target() == "ci":
        from tests.ci_postgres_target import credential as ci_credential

        return ci_credential(name)
    if selected_target() == "docker":
        from tests.docker_postgres_target import credential as docker_credential

        return docker_credential(name)
    return (ROOT / name).read_text(encoding="ascii").strip()


def connect(*, database=DATABASE, role=APP_ROLE, schema="public", password=None, autocommit=True):
    if selected_target() == "recovery":
        from scripts.recovery_runtime import application_connection

        if (database, role, password) != (DATABASE, APP_ROLE, None) or os.getenv("DRYLEAF_RECOVERY_MODE") != "test":
            raise RuntimeError("Unexpected recovery test role or database.")
        return application_connection(schema=None if schema == "public" else schema, autocommit=autocommit)
    if selected_target() == "ci":
        from tests.ci_postgres_target import connect as ci_connect

        return ci_connect(database=database, role=role, schema=schema, password=password, autocommit=autocommit)
    if selected_target() == "docker":
        from tests import docker_postgres_target

        if (database, role) == (
            docker_postgres_target.DEVELOPMENT_DATABASE,
            docker_postgres_target.DEVELOPMENT_ROLE,
        ):
            if schema != "public" or password is not None:
                raise RuntimeError("The development target is only available to the local application runtime.")
            return docker_postgres_target.connect_development(
                database=database,
                role=role,
                autocommit=autocommit,
            )
        return docker_postgres_target.connect(
            database=database,
            role=role,
            schema=schema,
            password=password,
            autocommit=autocommit,
        )
    if (database, role) not in {(DATABASE, APP_ROLE), (DATABASE, ADMIN_ROLE), ("postgres", ADMIN_ROLE)}:
        raise RuntimeError("Database and role are outside the approved Final Integration target")
    if any(key.upper().startswith("PG") for key in os.environ):
        raise RuntimeError("Unexpected inherited PG environment configuration")
    if not re.fullmatch(r"public|integration_[0-9a-f]{32}", schema):
        raise RuntimeError("Unexpected integration schema")
    expected_identifier = cluster_identifier()
    connection = psycopg.connect(
        host=HOST, hostaddr=HOST, port=PORT, dbname=database, user=role,
        password=password if password is not None else credential("app.password"),
        connect_timeout=5, sslmode="disable", gssencmode="disable", autocommit=autocommit,
        options=f"-c search_path={schema},pg_catalog -c statement_timeout=15000",
    )
    try:
        verify(connection, database, role, expected_identifier)
        if not autocommit:
            connection.rollback()
        return connection
    except BaseException:
        connection.close()
        raise


def migrate(connection, *, bootstrap=False, migrations=MIGRATIONS):
    from app.models.user import User

    if bootstrap:
        with connection.transaction():
            connection.execute(str(CreateTable(User.__table__).compile(dialect=dialect())))
    for filename in migrations:
        with connection.transaction():
            if filename == MIGRATIONS[-1]:
                connection.execute("SET LOCAL lock_timeout = '5s'")
                connection.execute("SET LOCAL statement_timeout = '30s'")
            connection.execute((BACKEND / "migrations" / filename).read_text(encoding="utf-8"))


@contextmanager
def isolated_schema():
    if selected_target() == "recovery":
        from scripts.recovery_runtime import temporary_schema

        with temporary_schema(bootstrap=False) as schema:
            yield schema
        return
    if selected_target() == "docker":
        from tests.docker_postgres_target import isolated_schema as docker_schema

        with docker_schema() as schema:
            yield schema
        return
    name = f"integration_{uuid4().hex}"
    with connect(role=ADMIN_ROLE, password=credential("admin.password")) as conn:
        conn.execute(sql.SQL("CREATE SCHEMA {} AUTHORIZATION {}").format(sql.Identifier(name), sql.Identifier(APP_ROLE)))
    try:
        yield name
    finally:
        with connect(role=ADMIN_ROLE, password=credential("admin.password")) as conn:
            conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(name)))


@contextmanager
def isolated_engine():
    if selected_target() == "docker":
        from tests.docker_postgres_target import isolated_engine as docker_engine

        with docker_engine() as db:
            yield db
        return
    with isolated_schema() as schema:
        with connect(schema=schema) as conn:
            migrate(conn, bootstrap=True)
        db = create_engine("postgresql+psycopg://", creator=lambda: connect(schema=schema, autocommit=False))
        try:
            yield db
        finally:
            db.dispose()
