"""Provision and verify the isolated DryLeaf password recovery baseline."""
import argparse
import csv
import json
import os
import re
import secrets
import smtplib
import socket
import stat
import subprocess
import sys
from contextlib import contextmanager
from email.message import EmailMessage
from pathlib import Path
from time import monotonic, sleep
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

import psycopg
from dotenv import dotenv_values
from psycopg import sql
from sqlalchemy.dialects.postgresql import dialect
from sqlalchemy.schema import CreateTable

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.models.user import User  # noqa: E402
from app.models.password_recovery import AuthMailJob, AuthRateLimit, PasswordResetToken  # noqa: E402

ROOT = BACKEND / ".password-recovery"
PROJECT = "dryleaf-password-recovery"
VOLUME = f"{PROJECT}-postgres-data"
LABEL = "dryleaf.recovery.instance"
IMAGE = "postgres:17.11@sha256:996e9dc583ba9f0265a2c75547a9c95fb22c251e394749cab205a0a00e1856a1"
MAIL_IMAGE = "axllent/mailpit:v1.35.1"
HOST = "127.0.0.1"
DATABASES = {mode: f"dryleaf_forgot_password_{mode}" for mode in ("dev", "test")}
MIGRATIONS = (
    "001_create_products_and_cart_items.sql",
    "002_add_product_availability.sql",
    "003_create_orders_and_fulfillments.sql",
    "004_add_password_recovery.sql",
)
RECOVERY_MODELS = (PasswordResetToken, AuthRateLimit, AuthMailJob)
RECOVERY_UPDATES = {
    "password_reset_tokens": ("used_at", "revoked_at"),
    "auth_rate_limits": ("attempt_count", "expires_at"),
    "auth_mail_jobs": (
        "status", "attempt_count", "scheduled_at", "lease_owner", "lease_expires_at",
        "completed_at", "failure_code",
    ),
}
ACCOUNTS = {
    "buyer": ("Recovery Demo Buyer", "recovery-buyer@example.com"),
    "seller": ("Recovery Demo Seller", "recovery-seller@example.com"),
}
TABLES = {"users", "products", "cart_items", "orders", "order_fulfillments", "order_items"}
FOREIGN_KEYS = {
    "products_seller_id_fkey": ("products", "users"),
    "cart_items_buyer_id_fkey": ("cart_items", "users"),
    "cart_items_product_id_fkey": ("cart_items", "products"),
    "orders_buyer_id_fkey": ("orders", "users"),
    "order_fulfillments_order_id_fkey": ("order_fulfillments", "orders"),
    "order_fulfillments_seller_id_fkey": ("order_fulfillments", "users"),
    "order_items_fulfillment_id_fkey": ("order_items", "order_fulfillments"),
    "order_items_product_id_fkey": ("order_items", "products"),
}
CONSTRAINTS = {
    "ck_users_role", "users_email_key",
    "ck_products_price_positive", "ck_products_stock_nonnegative",
    "ck_cart_items_quantity_positive", "uq_cart_items_buyer_product",
    "uq_orders_buyer_key", "ck_orders_total_nonnegative", "ck_orders_payment_method",
    "ck_orders_payment_status", "uq_order_fulfillments_order_seller",
    "ck_order_fulfillments_subtotal_nonnegative", "ck_order_fulfillments_status",
    "ck_order_fulfillments_cancelled_at", "ck_order_items_price_positive",
    "ck_order_items_quantity_positive", "ck_order_items_subtotal",
    "uq_order_items_fulfillment_product",
}


class SetupError(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise SetupError(message)


def owner(mode):
    return f"dryleaf_recovery_{mode}_owner"


def app_role(mode):
    return f"dryleaf_recovery_{mode}_app"


def command(args, *, env=None):
    result = subprocess.run(
        args, cwd=BACKEND, env=env, capture_output=True, text=True, encoding="utf-8",
        errors="replace", timeout=240,
    )
    # Docker and SQL diagnostics can include local configuration. Keep output private.
    require(result.returncode == 0, f"{args[0]} operation failed ({result.returncode}).")
    return result.stdout


def safe_path(path):
    require(
        not stat.S_ISLNK(path.lstat().st_mode)
        and not (getattr(path.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT),
        "Refusing a linked recovery configuration path.",
    )
    return path


def secure_directory():
    ROOT.mkdir(mode=0o700, exist_ok=True)
    safe_path(ROOT)
    if os.name == "nt":
        user_sid = next(csv.reader(command(["whoami", "/user", "/fo", "csv", "/nh"]).splitlines()))[1]
        require(re.fullmatch(r"S-1-(?:\d+-)*\d+", user_sid), "Could not determine Windows user SID.")
        command([
            "icacls", str(ROOT), "/inheritance:r", "/grant:r",
            f"*{user_sid}:(OI)(CI)F", "*S-1-5-18:(OI)(CI)F",
        ])
        command(["icacls", str(ROOT), "/remove", "*S-1-5-32-544", "*S-1-3-4"])
    else:
        ROOT.chmod(0o700)


def write_private(name, text):
    with open(ROOT / name, "x", encoding="utf-8", newline="\n", opener=private_opener) as file:
        file.write(text)


def private_opener(path, flags):
    return os.open(path, flags, 0o600)


def file_text(name):
    return safe_path(ROOT / name).read_text(encoding="utf-8")


def validate_ports(ports):
    require(
        set(ports) == {"pg", "smtp", "mail"}
        and all(type(port) is int and 1024 <= port <= 65535 and port != 5432 for port in ports.values())
        and len(set(ports.values())) == 3,
        "Unsafe recovery port configuration.",
    )


def select_ports():
    ports = {}
    for key, preferred in (("pg", 55433), ("smtp", 1025), ("mail", 8025)):
        for port in range(preferred, preferred + 100):
            if port in ports.values():
                continue
            with socket.socket() as probe:
                try:
                    if os.name == "nt":
                        probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                    probe.bind((HOST, port))
                except OSError:
                    continue
                ports[key] = port
                break
        require(key in ports, f"No available loopback port for {key}.")
    return ports


def load_state():
    safe_path(ROOT)
    state = json.loads(file_text("instance.json"))
    validate_ports(state["ports"])
    require(re.fullmatch(r"[0-9a-f]{32}", str(state["instance"])), "Invalid recovery instance identifier.")
    return state


def initialize_state(state):
    secure_directory()
    require(not any(ROOT.iterdir()), "Recovery configuration directory is already populated.")
    write_private("bootstrap.secret", secrets.token_hex(32) + "\n")
    for mode, database in DATABASES.items():
        values = {
            "DB_HOST": HOST, "DB_PORT": state["ports"]["pg"], "DB_NAME": database,
            "DB_USER": app_role(mode), "DB_PASSWORD": secrets.token_hex(32),
            "JWT_SECRET_KEY": secrets.token_hex(32),
            "SMTP_HOST": HOST, "SMTP_PORT": state["ports"]["smtp"],
            "SMTP_SECURITY": "none", "MAILPIT_UI_PORT": state["ports"]["mail"],
        }
        write_private(f"{mode}.env", "".join(f"{key}={value}\n" for key, value in values.items()))
    write_private("synthetic-logins.json", json.dumps({
        role: {"email": email, "password": secrets.token_urlsafe(24)}
        for role, (_, email) in ACCOUNTS.items()
    }, indent=2) + "\n")
    write_private("instance.json", json.dumps(state) + "\n")


class Docker:
    def __init__(self):
        env = os.environ.copy()
        for key in list(env):
            if key.startswith(("DOCKER_", "COMPOSE_", "RECOVERY_")):
                del env[key]
        self.env = env
        self.context = "desktop-linux" if os.name == "nt" else "default"
        endpoint = self.run("context", "inspect", self.context, "--format", "{{.Endpoints.docker.Host}}")
        allowed = {"npipe:////./pipe/dockerDesktopLinuxEngine", "unix:///var/run/docker.sock"}
        require(endpoint in allowed, "Docker context does not point to a supported local daemon.")
        require(self.run("info", "--format", "{{.OSType}}") == "linux", "Docker Linux engine is required.")

    def run(self, *args):
        return command(["docker", "--context", self.context, *args], env=self.env).strip()

    def compose(self, state, *args):
        ports = state["ports"]
        env = dict(
            self.env, RECOVERY_INSTANCE=state["instance"], RECOVERY_PG_PORT=str(ports["pg"]),
            RECOVERY_SMTP_PORT=str(ports["smtp"]), RECOVERY_MAIL_UI_PORT=str(ports["mail"]),
        )
        return command([
            "docker", "--context", self.context, "compose", "--env-file", ".env.password-recovery.example",
            "--project-name", PROJECT, "--file", "docker-compose.password-recovery.yml", *args,
        ], env=env)

    def resources(self, state=None, *, running=False):
        filters = {
            "container": ("ps", "-a", "--format", "{{.Names}}"),
            "volume": ("volume", "ls", "--format", "{{.Name}}"),
            "network": ("network", "ls", "--format", "{{.Name}}"),
        }
        existing = {kind: set(self.run(*args).splitlines()) for kind, args in filters.items()}
        project_containers = self.run(
            "ps", "-a", "--filter", f"label=com.docker.compose.project={PROJECT}", "--format", "{{.Names}}",
        ).splitlines()
        containers = {f"{PROJECT}-postgres", f"{PROJECT}-mailpit"}
        require(set(project_containers) <= containers, "Unexpected container in the recovery Compose project.")
        resources = {}
        for kind, names in (("container", containers), ("volume", {VOLUME}), ("network", {PROJECT})):
            for name in names & existing[kind]:
                require(state is not None, f"Refusing to adopt an existing {kind}: {name}.")
                detail = json.loads(self.run(kind, "inspect", name))[0]
                labels = (detail["Config"].get("Labels") if kind == "container" else detail.get("Labels")) or {}
                require(
                    labels.get(LABEL) == state["instance"]
                    and labels.get("com.docker.compose.project") == PROJECT,
                    f"Ownership check failed for {name}.",
                )
                resources[name] = detail
        if running:
            require(set(resources) == containers | {VOLUME, PROJECT}, "A recovery Docker resource is missing.")
        if state is not None:
            ports = state["ports"]
            for service, image, bindings in (
                ("postgres", IMAGE, {"5432/tcp": ports["pg"]}),
                ("mailpit", MAIL_IMAGE, {"1025/tcp": ports["smtp"], "8025/tcp": ports["mail"]}),
            ):
                detail = resources.get(f"{PROJECT}-{service}")
                if detail is None:
                    continue
                require(
                    detail["Config"]["Labels"].get("com.docker.compose.service") == service
                    and detail["Config"]["Image"] == image,
                    f"Unexpected service or image for {service}.",
                )
                expected = {port: [{"HostIp": HOST, "HostPort": str(host_port)}]
                            for port, host_port in bindings.items()}
                require(detail["HostConfig"]["PortBindings"] == expected, f"Unexpected bindings for {service}.")
                if running:
                    require(detail["State"]["Running"], f"The {service} container is not running.")
                    actual = {port: value for port, value in detail["NetworkSettings"]["Ports"].items() if value}
                    require(actual == expected, f"Unexpected active bindings for {service}.")
            postgres = resources.get(f"{PROJECT}-postgres")
            if postgres is not None:
                data_mount = [mount for mount in postgres["Mounts"]
                              if mount["Destination"] == "/var/lib/postgresql/data"]
                require(
                    len(data_mount) == 1 and data_mount[0]["Type"] == "volume"
                    and data_mount[0]["Name"] == VOLUME,
                    "PostgreSQL data mount does not match the recovery volume.",
                )
        return resources

    def system_identifier(self, resources):
        container = resources[f"{PROJECT}-postgres"]["Id"]
        report = self.run("exec", "--env", "LC_ALL=C", container, "pg_controldata", "/var/lib/postgresql/data")
        match = re.search(r"^Database system identifier:\s*(\d+)\s*$", report, re.MULTILINE)
        require(match is not None, "Docker PostgreSQL system identifier was unavailable.")
        return match.group(1)


def environment_for(mode, state):
    path = safe_path(ROOT / f"{mode}.env")
    config = dotenv_values(path, interpolate=False)
    validate_target(config["DB_HOST"], int(config["DB_PORT"]), config["DB_NAME"], config["DB_USER"], mode, state)
    require(re.fullmatch(r"[0-9a-f]{64}", config.get("DB_PASSWORD") or ""), "Invalid local database credential file.")
    require(re.fullmatch(r"[0-9a-f]{64}", config.get("JWT_SECRET_KEY") or ""), "Invalid local JWT configuration.")
    return config


def validate_target(host, port, database, user, mode, state):
    validate_ports(state["ports"])
    expected = {
        "maintenance": ("postgres", "postgres"),
        "dev": (DATABASES["dev"], app_role("dev")),
        "test": (DATABASES["test"], app_role("test")),
        "dev_admin": (DATABASES["dev"], "postgres"),
        "test_admin": (DATABASES["test"], "postgres"),
    }
    require(
        host == HOST and type(port) is int and port == state["ports"]["pg"]
        and expected.get(mode) == (database, user),
        "Unsafe PostgreSQL connection target. Connection refused before opening a socket.",
    )


@contextmanager
def connect_verified(host, port, database, user, password, mode, state, system_id, *, read_only=False):
    with verified_connection(host, port, database, user, password, mode, state, system_id) as conn:
        if read_only:
            conn.execute("SET default_transaction_read_only = on")
        yield conn


def verified_connection(host, port, database, user, password, mode, state, system_id):
    validate_target(host, port, database, user, mode, state)
    conn = psycopg.connect(
        host=host, hostaddr=HOST, port=port, dbname=database, user=user, password=password,
        connect_timeout=4, sslmode="disable", gssencmode="disable", options="",
        application_name="dryleaf-password-recovery", autocommit=True,
    )
    try:
        result = conn.execute("""
            SELECT current_database(), current_user, current_setting('server_version_num')::integer,
                   current_setting('dryleaf.recovery_instance', true), inet_server_port()
        """).fetchone()
        require(
            result[:2] == (database, user) and 170000 <= result[2] < 180000
            and result[3:] == (state["instance"], 5432),
            "Connected PostgreSQL identity differs from the guarded instance.",
        )
        actual = conn.execute("SELECT system_identifier::text FROM pg_catalog.pg_control_system()").fetchone()[0]
        require(actual == system_id, "PostgreSQL system identifier differs from the Docker volume.")
        return conn
    except BaseException:
        conn.close()
        raise


def schema_snapshot(conn, schema="public"):
    columns = conn.execute("""
        SELECT table_name, column_name, data_type, is_nullable, column_default,
               character_maximum_length, numeric_precision, numeric_scale, is_identity, identity_generation
          FROM information_schema.columns WHERE table_schema = %s
         ORDER BY table_name, ordinal_position
    """, (schema,)).fetchall()
    constraints = conn.execute("""
        SELECT r.relname, c.conname, c.contype::text, f.relname, pg_get_constraintdef(c.oid)
          FROM pg_constraint c JOIN pg_class r ON r.oid = c.conrelid
          JOIN pg_namespace n ON n.oid = r.relnamespace
          LEFT JOIN pg_class f ON f.oid = c.confrelid
         WHERE n.nspname = %s ORDER BY r.relname, c.conname
    """, (schema,)).fetchall()
    indexes = conn.execute("""
        SELECT tablename, indexname, indexdef FROM pg_indexes
         WHERE schemaname = %s ORDER BY tablename, indexname
    """, (schema,)).fetchall()
    return columns, constraints, indexes


def baseline(snapshot):
    columns, constraints, indexes = snapshot
    columns = [row for row in columns if row[0] in TABLES and row[:2] != ("users", "auth_version")]
    constraints = [row for row in constraints if row[0] in TABLES and row[1] != "ck_users_auth_version_nonnegative"]
    indexes = [row for row in indexes if row[0] in TABLES]
    require({row[0] for row in columns} == TABLES, "Unexpected baseline table set.")
    actual_constraints = {row[1] for row in constraints if row[2] in ("c", "u")}
    require(actual_constraints == CONSTRAINTS, f"Baseline constraints differ: {sorted(actual_constraints ^ CONSTRAINTS)}.")
    require({row[0] for row in constraints if row[2] == "p"} == TABLES, "Baseline primary keys differ.")
    require({row[1]: (row[0], row[3]) for row in constraints if row[2] == "f"} == FOREIGN_KEYS,
            "Baseline foreign keys differ.")
    require(any(row[:5] == ("products", "is_active", "boolean", "NO", "true") for row in columns),
            "Product availability migration was not verified.")
    return columns, constraints, indexes


def recovery_installed(snapshot):
    columns, constraints, indexes = snapshot
    tables = {row[0] for row in columns}
    recovery_tables = {model.__tablename__ for model in RECOVERY_MODELS}
    require(tables in (TABLES, TABLES | recovery_tables), "Unexpected or partial recovery table set.")
    auth_column = [row for row in columns if row[:2] == ("users", "auth_version")]
    auth_check = [row for row in constraints if row[:2] == ("users", "ck_users_auth_version_nonnegative")]
    if auth_column or auth_check or tables != TABLES:
        require(
            len(auth_column) == len(auth_check) == 1
            and auth_column[0][2:5] == ("integer", "NO", "0")
            and auth_check[0][2:] == ("c", None, "CHECK ((auth_version >= 0))"),
            "Unexpected users.auth_version definition.",
        )
    if tables == TABLES:
        return False

    for model in RECOVERY_MODELS:
        table = model.__table__
        expected = [(col.name, "YES" if col.nullable else "NO") for col in table.columns]
        actual = [(row[1], row[3]) for row in columns if row[0] == table.name]
        require(actual == expected, f"Unexpected recovery columns for {table.name}.")
        expected_names = {item.name for item in table.constraints if item.name} | {f"{table.name}_pkey"}
        require(
            {row[1] for row in constraints if row[0] == table.name} == expected_names,
            f"Unexpected recovery constraints for {table.name}.",
        )
        index_names = expected_names & {f"{table.name}_pkey", "uq_password_reset_tokens_digest"}
        index_names |= {index.name for index in table.indexes}
        require(
            {row[1] for row in indexes if row[0] == table.name} == index_names,
            f"Unexpected recovery indexes for {table.name}.",
        )
    return True


def grant_recovery_permissions(conn, role, schema="public"):
    role_id = sql.Identifier(role)
    for table, columns in RECOVERY_UPDATES.items():
        table_id = sql.Identifier(schema, table)
        conn.execute(sql.SQL("REVOKE ALL PRIVILEGES ON TABLE {} FROM PUBLIC, {}").format(table_id, role_id))
        conn.execute(sql.SQL("GRANT SELECT, INSERT, DELETE ON TABLE {} TO {}").format(table_id, role_id))
        conn.execute(sql.SQL("GRANT UPDATE ({}) ON TABLE {} TO {}").format(
            sql.SQL(", ").join(map(sql.Identifier, columns)), table_id, role_id,
        ))
    for table in ("password_reset_tokens", "auth_mail_jobs"):
        sequence = sql.Identifier(schema, f"{table}_id_seq")
        conn.execute(sql.SQL("REVOKE ALL PRIVILEGES ON SEQUENCE {} FROM PUBLIC, {}").format(sequence, role_id))


def verify_recovery_permissions(conn, role):
    for model in RECOVERY_MODELS:
        table = model.__tablename__
        privileges = conn.execute("""
            SELECT privilege, has_table_privilege(%s, %s, privilege)
            FROM unnest(ARRAY['SELECT','INSERT','DELETE','UPDATE','TRUNCATE','REFERENCES','TRIGGER']) AS privilege
        """, (role, f"public.{table}")).fetchall()
        require({privilege for privilege, granted in privileges if granted} == {"SELECT", "INSERT", "DELETE"},
                f"Unexpected recovery table privileges for {table}.")
        column_privileges = conn.execute("""
            SELECT column_name, has_column_privilege(%s, %s, column_name::text, 'UPDATE')
            FROM information_schema.columns WHERE table_schema = 'public' AND table_name = %s
        """, (role, f"public.{table}", table)).fetchall()
        require({column for column, granted in column_privileges if granted} == set(RECOVERY_UPDATES[table]),
                f"Unexpected recovery column privileges for {table}.")
    for table in ("password_reset_tokens", "auth_mail_jobs"):
        require(not conn.execute(
            "SELECT has_sequence_privilege(%s, %s, 'USAGE, SELECT, UPDATE')",
            (role, f"public.{table}_id_seq"),
        ).fetchone()[0], f"Unexpected direct identity sequence privileges for {table}.")


def ensure_role(conn, role, password=None):
    flags = conn.execute("""
        SELECT rolcanlogin, rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls,
               EXISTS (SELECT FROM pg_auth_members WHERE member = r.oid)
          FROM pg_roles r WHERE rolname = %s
    """, (role,)).fetchone()
    if flags is None:
        statement = sql.SQL("CREATE ROLE {} ").format(sql.Identifier(role))
        if password is None:
            conn.execute(statement + sql.SQL("NOLOGIN"))
        else:
            conn.execute(statement + sql.SQL("LOGIN PASSWORD {}").format(sql.Literal(password)))
    else:
        require(flags == (password is not None, False, False, False, False, False, False),
                "An isolated database role has unexpected privileges.")


def open_admin(state, system_id, password, mode=None, *, read_only=False):
    database = DATABASES[mode] if mode else "postgres"
    return connect_verified(
        HOST, state["ports"]["pg"], database, "postgres", password,
        f"{mode}_admin" if mode else "maintenance", state, system_id, read_only=read_only,
    )


def setup_database(state, system_id, admin_password, mode):
    database = DATABASES[mode]
    config = environment_for(mode, state)
    database_id, owner_id, app_id = map(sql.Identifier, (database, owner(mode), app_role(mode)))
    with open_admin(state, system_id, admin_password) as admin:
        admin.execute("SELECT pg_advisory_lock(347102156)")
        ensure_role(admin, owner(mode))
        ensure_role(admin, app_role(mode), config["DB_PASSWORD"])
        pg_owner = admin.execute(
            "SELECT pg_get_userbyid(datdba) FROM pg_database WHERE datname = %s", (database,),
        ).fetchone()
        if pg_owner is None:
            admin.execute(sql.SQL("CREATE DATABASE {} OWNER {} TEMPLATE template0").format(database_id, owner_id))
        else:
            require(pg_owner == (owner(mode),), "Recovery database owner differs from configuration.")
        admin.execute(sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(database_id))
        admin.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(database_id, app_id))
        with open_admin(state, system_id, admin_password, mode) as conn, conn.transaction():
            conn.execute(sql.SQL("GRANT EXECUTE ON FUNCTION pg_catalog.pg_control_system() TO {}").format(app_id))
            conn.execute(sql.SQL("SET LOCAL ROLE {}").format(owner_id))
            relations = conn.execute("""
                SELECT relname FROM pg_class WHERE relnamespace = 'public'::regnamespace
            """).fetchall()
            if not relations:
                conn.execute(str(CreateTable(User.__table__).compile(dialect=dialect())))
                for filename in MIGRATIONS[:-1]:
                    conn.execute((BACKEND / "migrations" / filename).read_text(encoding="utf-8"))
            snapshot = schema_snapshot(conn)
            baseline(snapshot)
            installed = recovery_installed(snapshot)
            conn.execute("REVOKE ALL ON SCHEMA public FROM PUBLIC")
            conn.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(app_id))
            conn.execute(sql.SQL("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {}").format(app_id))
            conn.execute(sql.SQL("GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO {}").format(app_id))
            conn.execute(sql.SQL(
                "ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {}"
            ).format(app_id))
            conn.execute(sql.SQL("ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE ON SEQUENCES TO {}").format(app_id))
            if installed:
                grant_recovery_permissions(conn, app_role(mode))
    print(f"{database}: verified baseline migrations 001-003.")


def open_app(state, system_id, mode, *, read_only=False):
    config = environment_for(mode, state)
    return connect_verified(
        config["DB_HOST"], int(config["DB_PORT"]), config["DB_NAME"], config["DB_USER"],
        config["DB_PASSWORD"], mode, state, system_id, read_only=read_only,
    )


def existing_users(conn):
    return conn.execute(
        "SELECT id, name, email, hashed_password, role FROM public.users ORDER BY id",
    ).fetchall()


def verify_migrated(conn, mode, *, require_stage04_empty=False):
    snapshot = schema_snapshot(conn)
    baseline(snapshot)
    require(recovery_installed(snapshot), "Migration 004 is not installed.")
    verify_recovery_permissions(conn, app_role(mode))
    if not require_stage04_empty:
        return snapshot
    versions = conn.execute("SELECT auth_version FROM public.users ORDER BY id").fetchall()
    require(versions == ([(0,), (0,)] if mode == "dev" else []), "Unexpected Stage 04 account versions.")
    for model in RECOVERY_MODELS:
        table = sql.Identifier("public", model.__tablename__)
        require(conn.execute(sql.SQL("SELECT count(*) FROM {}").format(table)).fetchone() == (0,),
                "A Stage 04 recovery table contains persistent fixtures.")
    return snapshot


def migrate_recovery(state, system_id, admin_password, mode):
    require(state["ports"]["pg"] == 55433, "Stage 04 is authorized only on host port 55433.")
    if mode == "dev":
        with open_admin(state, system_id, admin_password, "test", read_only=True) as conn:
            verify_migrated(conn, "test", require_stage04_empty=True)
        check_accounts(state, system_id)

    with open_admin(state, system_id, admin_password, mode) as conn, conn.transaction():
        conn.execute("SET LOCAL lock_timeout = '5s'")
        conn.execute("SET LOCAL statement_timeout = '30s'")
        conn.execute("SET LOCAL search_path TO public")
        conn.execute("SELECT pg_advisory_xact_lock(347102158)")
        conn.execute("LOCK TABLE public.users IN SHARE ROW EXCLUSIVE MODE")
        before = existing_users(conn)
        require(len(before) == (2 if mode == "dev" else 0), "Unexpected pre-migration user count.")
        snapshot = schema_snapshot(conn)
        prior_baseline = baseline(snapshot)
        installed = recovery_installed(snapshot)
        if not installed:
            conn.execute(sql.SQL("SET LOCAL ROLE {}").format(sql.Identifier(owner(mode))))
            conn.execute((BACKEND / "migrations" / MIGRATIONS[-1]).read_text(encoding="utf-8"))
            grant_recovery_permissions(conn, app_role(mode))
            conn.execute("RESET ROLE")
        installed_snapshot = verify_migrated(conn, mode, require_stage04_empty=True)
        require(baseline(installed_snapshot) == prior_baseline, "Migration changed the baseline schema.")
        require(existing_users(conn) == before, "Migration changed a pre-existing user value.")
    with open_admin(state, system_id, admin_password, mode, read_only=True) as conn:
        verify_migrated(conn, mode, require_stage04_empty=True)
        require(existing_users(conn) == before, "Post-commit account values differ.")
    print(f"{DATABASES[mode]}: migration 004 {'already present' if installed else 'committed'}; "
          "schema, restricted grants, and original user values verified.")


def check_accounts(state, system_id, *, seed=False):
    # Use the existing password functions without loading the marketplace .env.
    os.environ["PYTHON_DOTENV_DISABLED"] = "1"
    os.environ["JWT_SECRET_KEY"] = environment_for("dev", state)["JWT_SECRET_KEY"]
    from app.core.security import hash_password, verify_password

    credentials = json.loads(file_text("synthetic-logins.json"))
    require(set(credentials) == set(ACCOUNTS), "Unexpected synthetic account configuration.")
    with open_app(state, system_id, "dev", read_only=not seed) as conn, conn.transaction():
        if seed:
            conn.execute("SELECT pg_advisory_xact_lock(347102157)")
        count = conn.execute("SELECT count(*) FROM public.users").fetchone()[0]
        require(count in ({0, 2} if seed else {2}), "Unexpected development account count.")
        for role, (name, email) in ACCOUNTS.items():
            entry = credentials[role]
            require(entry["email"] == email and len(entry["password"]) >= 24, "Invalid synthetic credentials.")
            if count == 0:
                conn.execute(
                    "INSERT INTO public.users (name,email,hashed_password,role) VALUES (%s,%s,%s,%s)",
                    (name, email, hash_password(entry["password"]), role),
                )
            else:
                account = conn.execute(
                    "SELECT name,role,hashed_password FROM public.users WHERE email=%s", (email,),
                ).fetchone()
                require(account and account[:2] == (name, role) and verify_password(entry["password"], account[2]),
                        "An existing development account differs from the synthetic configuration.")
    print("Development accounts: 1 synthetic buyer, 1 synthetic seller.")


def verify_databases(state, system_id, admin_password):
    fingerprints = []
    for mode, database in DATABASES.items():
        with open_admin(state, system_id, admin_password, mode, read_only=True) as conn:
            snapshot = schema_snapshot(conn)
            fingerprints.append(snapshot)
            baseline(snapshot)
            if recovery_installed(snapshot):
                verify_migrated(conn, mode)
            other = DATABASES["test" if mode == "dev" else "dev"]
            flags = conn.execute("""
                SELECT has_database_privilege(%s, %s, 'CONNECT'), has_database_privilege(%s, %s, 'CONNECT')
            """, (app_role(mode), database, app_role(mode), other)).fetchone()
            require(flags == (True, False), "Application database roles are not isolated.")
        with open_app(state, system_id, mode, read_only=True) as conn:
            count, schema_access = conn.execute("""
                SELECT (SELECT count(*) FROM public.users), has_schema_privilege(current_user, 'public', 'CREATE')
            """).fetchone()
            require(count == (2 if mode == "dev" else 0) and not schema_access,
                    "Unexpected account count or application schema permissions.")
            version = conn.execute("SHOW server_version").fetchone()[0]
            print(f"{database}: PostgreSQL {version}, {count} users, restricted role reachable on {HOST}:{state['ports']['pg']}.")
    require(fingerprints[0] == fingerprints[1], "Development and test baseline schemas differ.")
    if recovery_installed(fingerprints[0]):
        print("Schemas match: 6 baseline tables plus 3 recovery tables, with constraints and indexes verified.")
    else:
        print("Baseline schemas match: 6 tables, 8 foreign keys, constraints and indexes verified.")
    check_accounts(state, system_id)


def verify_mail(state, *, send=False):
    ports = state["ports"]
    opener = build_opener(ProxyHandler({}))
    subject = f"DryLeaf Stage 03 local check {state['instance']}"
    url = f"http://{HOST}:{ports['mail']}/api/v1/search?query=to%3Adryleaf-inbox%40example.com"
    deadline = monotonic() + 12
    sent = False
    while monotonic() < deadline:
        try:
            with opener.open(url, timeout=2) as response:
                messages = json.load(response)["messages"]
            if any(message["Subject"] == subject for message in messages):
                print(f"Mailpit verified at http://{HOST}:{ports['mail']} (SMTP {HOST}:{ports['smtp']}).")
                return
            if send and not sent:
                message = EmailMessage()
                message["From"] = "dryleaf-check@example.com"
                message["To"] = "dryleaf-inbox@example.com"
                message["Subject"] = subject
                message.set_content("Local DryLeaf development SMTP verification. No action required.")
                with smtplib.SMTP(HOST, ports["smtp"], timeout=3) as smtp:
                    smtp.send_message(message)
                sent = True
        except (URLError, OSError):
            pass
        sleep(0.5)
    raise SetupError("Mailpit did not confirm receipt of the local smoke-test message.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("start", "resume", "stop", "verify", "migrate-test", "migrate-dev"))
    action = parser.parse_args().action
    docker = Docker()
    if ROOT.exists():
        state = load_state()
        existing = docker.resources(state)
        if action == "resume":
            require(set(existing) == {PROJECT, VOLUME, PROJECT + "-postgres", PROJECT + "-mailpit"},
                    "Cannot resume an incomplete recovery environment.")
            require(state["ports"] == {"pg": 55433, "smtp": 1025, "mail": 8025}, "Unexpected recovery ports.")
        if action == "start":
            secure_directory()
    else:
        require(action == "start", "The recovery environment has not been provisioned.")
        docker.resources()
        state = {"instance": secrets.token_hex(16), "ports": select_ports()}
        initialize_state(state)

    if action == "stop":
        docker.compose(state, "stop", "postgres", "mailpit")
        print("Stopped recovery services. Containers and volume preserved.")
        return

    for mode in DATABASES:
        environment_for(mode, state)
    admin_password = file_text("bootstrap.secret").strip()
    require(re.fullmatch(r"[0-9a-f]{64}", admin_password), "Invalid local bootstrap credential file.")
    if action in ("start", "resume"):
        docker.compose(state, "up", "--detach", "--no-recreate", "--wait", "--wait-timeout", "75")
    resources = docker.resources(state, running=True)
    system_id = docker.system_identifier(resources)
    if action in ("migrate-test", "migrate-dev"):
        migrate_recovery(state, system_id, admin_password, action.split("-")[1])
        return
    if action == "start":
        for mode in DATABASES:
            setup_database(state, system_id, admin_password, mode)
        check_accounts(state, system_id, seed=True)
    verify_databases(state, system_id, admin_password)
    verify_mail(state, send=action in ("start", "resume"))
    print("\n" + docker.compose(state, "ps", "--format", "table {{.Name}}\t{{.Status}}\t{{.Ports}}"))


if __name__ == "__main__":
    try:
        main()
    except SetupError as error:
        sys.exit(f"Recovery setup stopped: {error}")
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired, psycopg.Error) as error:
        # Never include connection details, SQL statements, or local configuration in diagnostics.
        sys.exit(f"Recovery setup stopped: {type(error).__name__} ({getattr(error, 'sqlstate', None) or 'no SQLSTATE'}).")
