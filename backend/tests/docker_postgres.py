"""Provision and run DryLeaf against an explicitly approved local PostgreSQL container."""

import argparse
import json
import os
import secrets as random_secrets
import shutil
import socket
import subprocess
import sys
import time
from uuid import uuid4
from urllib.error import HTTPError, URLError
from pathlib import Path
from urllib.request import Request, urlopen

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

os.environ["PYTHON_DOTENV_DISABLED"] = "1"
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

import psycopg
from psycopg import sql
from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import dialect
from sqlalchemy.schema import CreateTable

from tests import docker_postgres_target as target

API_PORT, SERVE_FRONTEND_PORT, BROWSER_FRONTEND_PORT = 8000, 5173, 55173
API_URL = f"http://{target.HOST}:{API_PORT}"
SERVE_FRONTEND_URL = f"http://{target.HOST}:{SERVE_FRONTEND_PORT}"
BROWSER_FRONTEND_URL = f"http://{target.HOST}:{BROWSER_FRONTEND_PORT}"
BASELINE_TABLES = {
    "users",
    "products",
    "cart_items",
    "orders",
    "order_fulfillments",
    "order_items",
}
EXPECTED_TABLES = BASELINE_TABLES | {"password_reset_tokens", "auth_rate_limits", "auth_mail_jobs"}
PS_PROTECT_SCRIPT = target.BACKEND / "scripts" / "protect_docker_postgres_config.ps1"


def sanitize_pg_environment():
    for key in list(os.environ):
        if key.upper().startswith("PG"):
            del os.environ[key]


def protect_config_directory():
    powershell = shutil.which("powershell.exe") or shutil.which("powershell")
    if not powershell:
        raise RuntimeError("Windows PowerShell is required to protect the per-user Docker PostgreSQL configuration.")
    subprocess.run(
        [
            powershell,
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(PS_PROTECT_SCRIPT),
            "-Path",
            str(target.CONFIG_DIR),
        ],
        check=True,
        timeout=30,
        stdout=subprocess.DEVNULL,
    )


def write_json_private(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    data = json.dumps(value, indent=2, sort_keys=True) + "\n"
    try:
        with temporary.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(data)
        temporary.replace(path)
    finally:
        if temporary.exists():
            temporary.unlink()


def volume_exists():
    result = subprocess.run(
        ["docker", "volume", "inspect", target.VOLUME],
        capture_output=True,
        text=True,
        timeout=20,
    )
    return result.returncode == 0


def docker_resources_exist():
    result = subprocess.run(
        [
            "docker",
            "ps",
            "-a",
            "-q",
            "--filter",
            "label=com.docker.compose.project=" + target.PROJECT,
        ],
        capture_output=True,
        text=True,
        timeout=20,
        check=True,
    )
    return bool(result.stdout.strip())


def port_is_available():
    with socket.socket() as sock:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            sock.bind((target.HOST, target.PORT))
        except OSError:
            return False
    return True


def make_credentials():
    return {
        "bootstrap_password": random_secrets.token_urlsafe(48),
        "application_password": random_secrets.token_urlsafe(48),
        "integration_admin_password": random_secrets.token_urlsafe(48),
        "development_password": random_secrets.token_urlsafe(48),
        "jwt_secret": random_secrets.token_urlsafe(64),
    }


def prepare_credentials():
    protect_config_directory()
    if target.SECRETS_FILE.exists():
        credentials = target.credentials()
        if not (target.CONFIG_DIR / "postgres_bootstrap_password").is_file():
            raise RuntimeError("The local PostgreSQL secret set is incomplete; no database changes were made.")
        return credentials
    if volume_exists() or docker_resources_exist():
        raise RuntimeError(
            "A DryLeaf Docker volume or Compose container already exists without this user's credentials. "
            "Inspect it before taking any action; it will not be adopted or reset."
        )
    if not port_is_available():
        raise RuntimeError(
            "127.0.0.1:55433 is already in use. The existing listener was not modified."
        )
    credentials = make_credentials()
    write_json_private(target.SECRETS_FILE, credentials)
    secret_path = target.CONFIG_DIR / "postgres_bootstrap_password"
    secret_path.write_text(credentials["bootstrap_password"], encoding="ascii")
    return credentials


def compose_with_output(*args, timeout=600):
    result = target.compose(*args, timeout=timeout)
    if result.stdout.strip():
        print(result.stdout.strip())
    return result


def wait_for_healthy():
    for _ in range(120):
        try:
            container = target.assert_compose_target(require_running=True)
            return container
        except RuntimeError as error:
            if "not healthy" not in str(error):
                raise
            time.sleep(1)
    raise RuntimeError("The dedicated PostgreSQL container did not become healthy.")


def root_connection(database="postgres"):
    credentials = target.credentials()
    connection = psycopg.connect(
        host=target.HOST,
        hostaddr=target.HOST,
        port=target.PORT,
        dbname=database,
        user="postgres",
        password=credentials["bootstrap_password"],
        connect_timeout=5,
        sslmode="disable",
        gssencmode="disable",
        autocommit=True,
    )
    try:
        identity = connection.execute(
            "SELECT current_database(), current_user, "
            "pg_catalog.host(pg_catalog.inet_server_addr()), pg_catalog.inet_server_port(), "
            "pg_catalog.current_setting('data_directory'), "
            "pg_catalog.current_setting('server_version_num'), "
            "pg_catalog.current_setting('listen_addresses'), "
            "(pg_catalog.pg_control_system()).system_identifier::text"
        ).fetchone()
        info = connection.info
        container = target.assert_compose_target(require_running=True)
        if (
            (info.host, info.hostaddr, info.port, info.dbname, info.user)
            != (target.HOST, target.HOST, target.PORT, database, "postgres")
            or not identity
            or identity[:4] != ("postgres" if database == "postgres" else database, "postgres", container["container_ip"], target.SERVER_PORT)
            or identity[4:7] != (target.DATA_DIRECTORY, target.VERSION, "*")
            or not identity[7].isdigit()
        ):
            raise RuntimeError("Refusing an unexpected PostgreSQL server during controlled provisioning.")
        return connection, identity[7]
    except BaseException:
        connection.close()
        raise


def verify_scram(connection):
    rules = connection.execute(
        "SELECT type, auth_method, error FROM pg_catalog.pg_hba_file_rules ORDER BY rule_number"
    ).fetchall()
    if not rules or any(error or method != "scram-sha-256" for _, method, error in rules):
        raise RuntimeError("The Docker PostgreSQL target must use valid SCRAM-SHA-256 authentication rules.")
    if connection.execute("SHOW password_encryption").fetchone()[0] != "scram-sha-256":
        raise RuntimeError("The Docker PostgreSQL target is not configured for SCRAM password storage.")


def role_status(connection, role):
    return connection.execute(
        "SELECT rolcanlogin, rolsuper, rolcreatedb, rolcreaterole, "
        "rolpassword LIKE 'SCRAM-SHA-256$%%' "
        "FROM pg_catalog.pg_authid WHERE rolname = %s",
        (role,),
    ).fetchone()


def provision_objects(connection, credentials):
    role_names = (target.APP_ROLE, target.ADMIN_ROLE, target.DEVELOPMENT_ROLE)
    database_names = (target.DATABASE, target.DEVELOPMENT_DATABASE)
    existing_roles = {name: role_status(connection, name) for name in role_names}
    existing_databases = {
        name: connection.execute(
            "SELECT datallowconn FROM pg_catalog.pg_database WHERE datname = %s",
            (name,),
        ).fetchone()
        for name in database_names
    }
    if any(existing_roles.values()) or any(existing_databases.values()):
        raise RuntimeError(
            "The target already contains DryLeaf database objects without an approval record. "
            "It was not modified; inspect it before proceeding."
        )

    role_passwords = {
        target.APP_ROLE: credentials["application_password"],
        target.ADMIN_ROLE: credentials["integration_admin_password"],
        target.DEVELOPMENT_ROLE: credentials["development_password"],
    }
    for role, password in role_passwords.items():
        connection.execute(
            sql.SQL(
                "CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                "PASSWORD {}"
            ).format(sql.Identifier(role), sql.Literal(password))
        )
    for database in database_names:
        connection.execute(
            sql.SQL("CREATE DATABASE {} TEMPLATE template0 ENCODING 'UTF8'").format(
                sql.Identifier(database)
            )
        )

    restrict_public_database_connect(connection)
    for database, role in (
        (target.DATABASE, target.APP_ROLE),
        (target.DATABASE, target.ADMIN_ROLE),
        (target.DEVELOPMENT_DATABASE, target.DEVELOPMENT_ROLE),
    ):
        connection.execute(
            sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                sql.Identifier(database), sql.Identifier(role)
            )
        )
    connection.execute(
        sql.SQL("GRANT CONNECT, CREATE ON DATABASE {} TO {}").format(
            sql.Identifier(target.DATABASE), sql.Identifier(target.ADMIN_ROLE)
        )
    )
    for role in role_names:
        connection.execute(
            sql.SQL("GRANT pg_read_all_settings TO {}").format(sql.Identifier(role))
        )
        connection.execute(
            sql.SQL(
                "GRANT EXECUTE ON FUNCTION pg_catalog.pg_control_system() TO {}"
            ).format(sql.Identifier(role))
        )
    return True


def restrict_public_database_connect(connection):
    for database in (
        "postgres",
        "template1",
        target.DATABASE,
        target.DEVELOPMENT_DATABASE,
    ):
        connection.execute(
            sql.SQL("REVOKE CONNECT ON DATABASE {} FROM PUBLIC").format(
                sql.Identifier(database)
            )
        )


def initialize_schema(database, app_role, password, expected_system_identifier):
    connection, system_identifier = root_connection(database)
    try:
        if system_identifier != expected_system_identifier:
            raise RuntimeError("The Docker PostgreSQL system identifier changed before migration.")
        connection.execute(
            "SELECT pg_catalog.pg_advisory_lock(746329101, 1003)"
        )
        existing = {
            row[0]
            for row in connection.execute(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public'"
            ).fetchall()
        }
        if existing and existing not in (BASELINE_TABLES, EXPECTED_TABLES):
            raise RuntimeError(
                f"Refusing an unexpected existing schema in {database}; no migration was applied."
            )
        if not existing:
            from app.models.user import User

            with connection.transaction():
                connection.execute(
                    str(CreateTable(User.__table__).compile(dialect=dialect()))
                )
        migrations = (
            "001_create_products_and_cart_items.sql",
            "002_add_product_availability.sql",
            "003_create_orders_and_fulfillments.sql",
            "004_add_password_recovery.sql",
        )
        if not existing:
            pending_migrations = migrations
        elif existing == BASELINE_TABLES:
            pending_migrations = migrations[-1:]
        else:
            pending_migrations = ()
        for filename in pending_migrations:
            path = target.BACKEND / "migrations" / filename
            with connection.transaction():
                connection.execute("SET LOCAL lock_timeout = '5s'")
                connection.execute("SET LOCAL statement_timeout = '30s'")
                connection.execute(path.read_text(encoding="utf-8"))

        connection.execute(
            sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(
                sql.Identifier(app_role)
            )
        )
        connection.execute(
            sql.SQL("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {}").format(
                sql.Identifier(app_role)
            )
        )
        connection.execute(
            sql.SQL("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {}").format(
                sql.Identifier(app_role)
            )
        )
        connection.execute(
            sql.SQL(
                "ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT "
                "SELECT, INSERT, UPDATE, DELETE ON TABLES TO {}"
            ).format(sql.Identifier(app_role))
        )
        connection.execute(
            sql.SQL(
                "ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT "
                "USAGE, SELECT ON SEQUENCES TO {}"
            ).format(sql.Identifier(app_role))
        )
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public'"
            ).fetchall()
        }
        if tables != EXPECTED_TABLES:
            raise RuntimeError(f"The initialized {database} schema is incomplete.")
    finally:
        connection.close()

    engine = create_engine(
        "postgresql+psycopg://",
        creator=lambda: psycopg.connect(
            host=target.HOST,
            hostaddr=target.HOST,
            port=target.PORT,
            dbname=database,
            user=app_role,
            password=password,
            connect_timeout=5,
            sslmode="disable",
            gssencmode="disable",
        ),
    )
    try:
        with engine.connect() as connection:
            identity = target.assert_compose_target(require_running=True)
            raw_connection = connection.connection.driver_connection
            target.verify_connection(
                raw_connection,
                database,
                app_role,
                container=identity,
                approved={"system_identifier": expected_system_identifier},
            )
            privileges = connection.exec_driver_sql(
                "SELECT rolsuper, rolcreatedb, rolcreaterole, "
                "has_database_privilege(current_database(), 'CREATE'), "
                "has_schema_privilege('public', 'CREATE') "
                "FROM pg_catalog.pg_roles WHERE rolname = current_user"
            ).one()
            if privileges != (False, False, False, False, False):
                raise RuntimeError(f"The {app_role} application role has excessive privileges.")
    finally:
        engine.dispose()


def approval_record(system_identifier, docker_identity):
    return {
        "format": 1,
        "compose_project": target.PROJECT,
        "service": target.SERVICE,
        "host": target.HOST,
        "port": target.PORT,
        "database": target.DATABASE,
        "development_database": target.DEVELOPMENT_DATABASE,
        "server_version_num": target.VERSION,
        "system_identifier": system_identifier,
        "container_id": docker_identity["container_id"],
        "image_id": docker_identity["image_id"],
        "image_digest": docker_identity["image_digest"],
        "volume_name": docker_identity["volume_name"],
        "volume_created_at": docker_identity["volume_created_at"],
    }


def controlled_provision():
    if target.APPROVAL_FILE.is_file():
        ensure_approved_container_running()
        approved = target.approved_target()
        root, system_identifier = root_connection()
        try:
            if system_identifier != approved.get("system_identifier"):
                raise RuntimeError("The live Docker PostgreSQL cluster does not match the approved identity.")
            with root.transaction():
                restrict_public_database_connect(root)
                for database, role in (
                    (target.DATABASE, target.APP_ROLE),
                    (target.DATABASE, target.ADMIN_ROLE),
                    (target.DEVELOPMENT_DATABASE, target.DEVELOPMENT_ROLE),
                ):
                    root.execute(
                        sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                            sql.Identifier(database), sql.Identifier(role)
                        )
                    )
                root.execute(
                    sql.SQL("GRANT CREATE ON DATABASE {} TO {}").format(
                        sql.Identifier(target.DATABASE), sql.Identifier(target.ADMIN_ROLE)
                    )
                )
        finally:
            root.close()
        verify_target()
        print("The approved Docker PostgreSQL target is already provisioned and verified.")
        return
    credentials = prepare_credentials()
    try:
        compose_with_output("config", "--quiet", timeout=30)
        compose_with_output("pull", target.SERVICE)
        compose_with_output("up", "--detach", "--wait", target.SERVICE, timeout=180)
        docker_identity = wait_for_healthy()

        root, system_identifier = root_connection()
        try:
            verify_scram(root)
            provision_objects(root, credentials)
        finally:
            root.close()
        initialize_schema(
            target.DATABASE,
            target.APP_ROLE,
            credentials["application_password"],
            system_identifier,
        )
        initialize_schema(
            target.DEVELOPMENT_DATABASE,
            target.DEVELOPMENT_ROLE,
            credentials["development_password"],
            system_identifier,
        )

        target_record = approval_record(system_identifier, docker_identity)
        write_json_private(target.APPROVAL_FILE, target_record)
        verify_target()
        print(
            "Approved local PostgreSQL "
            f"{target.VERSION} (system identifier {system_identifier}) "
            f"at {target.HOST}:{target.PORT}; development and integration databases are isolated."
        )
    except (subprocess.CalledProcessError, psycopg.Error) as error:
        raise RuntimeError(
            "Docker PostgreSQL provisioning did not complete. Existing data was not reset or removed."
        ) from error


def verify_target():
    approved = target.approved_target()
    identity = target.assert_compose_target(approved=approved, require_running=True)
    if (
        approved.get("format") != 1
        or approved.get("compose_project") != target.PROJECT
        or approved.get("service") != target.SERVICE
        or approved.get("host") != target.HOST
        or approved.get("port") != target.PORT
        or approved.get("database") != target.DATABASE
        or approved.get("development_database") != target.DEVELOPMENT_DATABASE
        or approved.get("server_version_num") != target.VERSION
        or approved.get("system_identifier", "").isdigit() is False
    ):
        raise RuntimeError("The protected Docker PostgreSQL approval record is invalid.")

    with target.connect() as connection:
        target.verify_connection(
            connection,
            target.DATABASE,
            target.APP_ROLE,
            container=identity,
            approved=approved,
        )
        relations = {
            row[0]
            for row in connection.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema='public'"
            ).fetchall()
        }
        if relations != EXPECTED_TABLES:
            raise RuntimeError("The dedicated integration database schema is incomplete.")
        verify_role_privileges(
            connection,
            target.DEVELOPMENT_DATABASE,
            (False, False, False, False, False, False, False, False),
        )
    with target.connect_development(
        database=target.DEVELOPMENT_DATABASE,
        role=target.DEVELOPMENT_ROLE,
    ) as connection:
        target.verify_connection(
            connection,
            target.DEVELOPMENT_DATABASE,
            target.DEVELOPMENT_ROLE,
            container=identity,
            approved=approved,
        )
        relations = {
            row[0]
            for row in connection.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema='public'"
            ).fetchall()
        }
        if relations != EXPECTED_TABLES:
            raise RuntimeError("The persistent development database schema is incomplete.")
        verify_role_privileges(
            connection,
            target.DATABASE,
            (False, False, False, False, False, False, False, False),
        )
    with target.connect(role=target.ADMIN_ROLE) as connection:
        verify_role_privileges(
            connection,
            target.DEVELOPMENT_DATABASE,
            (False, False, False, True, False, False, False, False),
        )
    return identity


def verify_role_privileges(connection, other_database, expected):
    privileges = connection.execute(
        "SELECT rolsuper, rolcreatedb, rolcreaterole, "
        "has_database_privilege(current_database(), 'CREATE'), "
        "has_schema_privilege('public', 'CREATE'), "
        "has_database_privilege(%s, 'CONNECT'), "
        "has_database_privilege('postgres', 'CONNECT'), "
        "has_database_privilege('template1', 'CONNECT') "
        "FROM pg_catalog.pg_roles WHERE rolname = current_user",
        (other_database,),
    ).fetchone()
    if privileges != expected:
        raise RuntimeError(
            f"The {connection.info.user} role has privileges outside its assigned database."
        )


def write_reapproval(record):
    temporary = target.APPROVAL_FILE.with_suffix(".json.tmp")
    try:
        with temporary.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(record, stream, indent=2, sort_keys=True)
            stream.write("\n")
        temporary.replace(target.APPROVAL_FILE)
    finally:
        if temporary.exists():
            temporary.unlink()


def reapprove_recreated_container():
    old = target.approved_target()
    current = target.assert_compose_target(require_running=True)
    if old.get("container_id") == current["container_id"]:
        raise RuntimeError("The container is unchanged; no reapproval is needed.")
    if (
        old.get("image_id") != current["image_id"]
        or old.get("image_digest") != current["image_digest"]
        or old.get("volume_name") != current["volume_name"]
        or old.get("volume_created_at") != current["volume_created_at"]
    ):
        raise RuntimeError(
            "The image or persistent volume changed. This command only approves a recreated container "
            "using the previously approved image and exact same volume."
        )
    root, system_identifier = root_connection()
    try:
        if system_identifier != old.get("system_identifier"):
            raise RuntimeError("The PostgreSQL system identifier changed; refusing automatic reapproval.")
    finally:
        root.close()
    expected = "reapprove-container " + current["container_id"][:12]
    if input(f"Type '{expected}' to approve only this recreated container: ").strip() != expected:
        raise RuntimeError("Container reapproval was not confirmed.")
    write_reapproval(approval_record(system_identifier, current))
    verify_target()
    print("Recreated container approved; the existing volume and PostgreSQL system identifier were unchanged.")


def approve_replacement_cluster():
    if not target.APPROVAL_FILE.is_file() or not target.SECRETS_FILE.is_file():
        raise RuntimeError("Initial setup must use --mode provision; replacement approval is only for an existing target.")
    protect_config_directory()
    if docker_resources_exist():
        existing = target.assert_compose_target(require_running=False)
        if existing["state"] != "running" or existing["health"] != "healthy":
            compose_with_output("up", "--detach", "--wait", target.SERVICE, timeout=180)
    else:
        if not port_is_available():
            raise RuntimeError("The approved loopback port is occupied; the listener was not modified.")
        if volume_exists():
            volume = subprocess.run(
                ["docker", "volume", "inspect", target.VOLUME],
                check=True,
                capture_output=True,
                text=True,
                timeout=20,
            )
            labels = json.loads(volume.stdout)[0].get("Labels") or {}
            if (
                labels.get("com.docker.compose.project") != target.PROJECT
                or labels.get("com.docker.compose.volume") != "postgres_data"
            ):
                raise RuntimeError("The existing volume is not the dedicated DryLeaf Compose volume.")
        compose_with_output("up", "--detach", "--wait", target.SERVICE, timeout=180)

    identity = target.assert_compose_target(require_running=True)
    old = target.approved_target()
    root, new_system_identifier = root_connection()
    try:
        verify_scram(root)
        if new_system_identifier == old.get("system_identifier"):
            raise RuntimeError(
                "The PostgreSQL system identifier is unchanged. Use --mode reapprove for a container-only replacement."
            )
        expected = "approve-new-cluster " + new_system_identifier
        if input(
            "This operation initializes an empty replacement integration and development cluster. "
            f"Type '{expected}' to continue: "
        ).strip() != expected:
            raise RuntimeError("Replacement cluster approval was not confirmed.")
        credentials = target.credentials()
        provision_objects(root, credentials)
    finally:
        root.close()

    initialize_schema(
        target.DATABASE,
        target.APP_ROLE,
        credentials["application_password"],
        new_system_identifier,
    )
    initialize_schema(
        target.DEVELOPMENT_DATABASE,
        target.DEVELOPMENT_ROLE,
        credentials["development_password"],
        new_system_identifier,
    )
    write_reapproval(approval_record(new_system_identifier, identity))
    verify_target()
    print("The explicitly confirmed replacement cluster is initialized and approved.")


def process_environment(database, role, frontend_url):
    credentials = target.credentials()
    env = os.environ.copy()
    for key in list(env):
        if key.upper().startswith("PG"):
            del env[key]
    env.update(
        {
            "DRYLEAF_PG_TARGET": "docker",
            "PYTHON_DOTENV_DISABLED": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
            "DB_HOST": target.HOST,
            "DB_PORT": str(target.PORT),
            "DB_USER": role,
            "DB_PASSWORD": {
                target.APP_ROLE: credentials["application_password"],
                target.DEVELOPMENT_ROLE: credentials["development_password"],
            }[role],
            "DB_NAME": database,
            "JWT_SECRET_KEY": credentials["jwt_secret"],
            "CORS_ORIGINS": frontend_url,
            "VITE_API_URL": API_URL,
            "VITE_DATA_MODE": "api",
        }
    )
    env.pop("VITE_MARKETPLACE_CURRENCY", None)
    return env


def start_service(command, cwd, environment, url):
    process = subprocess.Popen(command, cwd=cwd, env=environment)
    try:
        for _ in range(150):
            if process.poll() is not None:
                raise RuntimeError(f"The service for {url} exited during startup.")
            try:
                with urlopen(url, timeout=1) as response:
                    return process, response.read()
            except OSError:
                time.sleep(0.2)
        raise RuntimeError(f"The service at {url} did not become ready.")
    except BaseException:
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=10)
        raise


def stop_process(process):
    if process.poll() is None:
        process.terminate()
        process.wait(timeout=10)


def run_servers(mode):
    frontend = target.BACKEND.parent / "frontend"
    if mode == "serve":
        database, role, frontend_url = (
            target.DEVELOPMENT_DATABASE,
            target.DEVELOPMENT_ROLE,
            SERVE_FRONTEND_URL,
        )
        frontend_port = SERVE_FRONTEND_PORT
    else:
        database, role, frontend_url = target.DATABASE, target.APP_ROLE, BROWSER_FRONTEND_URL
        frontend_port = BROWSER_FRONTEND_PORT

    environment = process_environment(database, role, frontend_url)
    if mode == "browser":
        environment.update(
            {
                "VITE_API_URL": API_URL,
                "VITE_DATA_MODE": "api",
                "VITE_MARKETPLACE_CURRENCY": "USD",
                "DRYLEAF_LIVE_API": API_URL,
                "DRYLEAF_PG_PYTHON": sys.executable,
                "DRYLEAF_PG_DATABASE": target.DATABASE,
            }
        )
    api_command = [
        sys.executable,
        "-m",
        "uvicorn",
        "tests.final_integration_api:app",
        "--host",
        target.HOST,
        "--port",
        str(API_PORT),
    ]
    node = shutil.which("node")
    if not node:
        raise RuntimeError("Node.js is required on PATH to start the DryLeaf frontend.")
    vite_command = [
        node,
        "node_modules/vite/bin/vite.js",
        "--host",
        target.HOST,
        "--port",
        str(frontend_port),
        "--strictPort",
    ]
    api = vite = None
    try:
        api, body = start_service(api_command, target.BACKEND, environment, API_URL + "/db-check")
        readiness = json.loads(body)
        if readiness != {"status": "connected", "database": database}:
            raise RuntimeError("FastAPI did not verify the configured PostgreSQL database.")
        vite, _ = start_service(vite_command, frontend, environment, frontend_url)
        if mode == "serve":
            print(
                f"DryLeaf is ready at {SERVE_FRONTEND_URL}. "
                "Press Ctrl+C to stop the local application services."
            )
            while api.poll() is None and vite.poll() is None:
                time.sleep(0.25)
            raise RuntimeError("A local DryLeaf service stopped unexpectedly.")

        playwright = [
            node,
            "node_modules/playwright/cli.js",
            "test",
            "--config",
            "playwright.postgres.config.js",
        ]
        return subprocess.run(playwright, cwd=frontend, env=environment, check=False).returncode
    finally:
        if vite is not None:
            stop_process(vite)
        if api is not None:
            stop_process(api)


def run_backend_tests():
    environment = os.environ.copy()
    for key in list(environment):
        if key.upper().startswith("PG"):
            del environment[key]
    environment.update(
        {
            "DRYLEAF_PG_TARGET": "docker",
            "DRYLEAF_FINAL_PG_TESTS": "1",
            "PYTHON_DOTENV_DISABLED": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
    )
    return subprocess.run(
        [
            sys.executable,
            "-B",
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "tests",
        ],
        cwd=target.BACKEND,
        env=environment,
        check=False,
    ).returncode


def ensure_approved_container_running():
    approved = target.approved_target()
    identity = target.assert_compose_target(
        approved=approved,
        require_running=False,
    )
    if identity["state"] != "running" or identity["health"] != "healthy":
        compose_with_output("up", "--detach", "--wait", target.SERVICE, timeout=180)
        wait_for_healthy()


def api_json(method, path, *, payload=None, token=None):
    headers = {"Accept": "application/json"}
    body = None
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = "Bearer " + token
    request = Request(
        API_URL + path,
        data=body,
        headers=headers,
        method=method,
    )
    try:
        with urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read())
    except HTTPError as error:
        raise RuntimeError(f"Persistent development API request {method} {path} returned HTTP {error.code}.") from error
    except URLError as error:
        raise RuntimeError(f"Persistent development API request {method} {path} failed.") from error


def register_persistence_account(role, suffix):
    unique = uuid4().hex
    account = {
        "name": f"Docker persistence {suffix}",
        "email": f"docker-{suffix}-{unique}@example.com",
        "password": random_secrets.token_urlsafe(24),
        "role": role,
    }
    status, _ = api_json("POST", "/auth/register", payload=account)
    if status != 201:
        raise RuntimeError(f"Could not create the synthetic {role} persistence account.")
    status, session = api_json(
        "POST",
        "/auth/login",
        payload={"email": account["email"], "password": account["password"]},
    )
    if status != 200 or not session.get("access_token"):
        raise RuntimeError(f"Could not authenticate the synthetic {role} persistence account.")
    token = session["access_token"]
    status, profile = api_json("GET", "/auth/me", token=token)
    if status != 200 or profile.get("role") != role or profile.get("email") != account["email"]:
        raise RuntimeError(f"The synthetic {role} account did not persist in PostgreSQL.")
    return account, token


def verify_persistence_records(seller_token, buyer_token, product_name, product_id):
    for role, token in (("seller", seller_token), ("buyer", buyer_token)):
        status, profile = api_json("GET", "/auth/me", token=token)
        if status != 200 or profile.get("role") != role:
            raise RuntimeError(f"The synthetic {role} account did not survive service restart.")
    status, inventory = api_json("GET", "/seller/products", token=seller_token)
    if status != 200 or not any(
        product.get("id") == product_id
        and product.get("name") == product_name
        and product.get("stock_quantity") == 7
        and product.get("price") == "8.25"
        for product in inventory.get("items", [])
    ):
        raise RuntimeError("The synthetic USD product did not survive service restart.")


def persistence_browser_check(frontend, environment):
    node = shutil.which("node")
    if not node:
        raise RuntimeError("Node.js is required for the browser persistence check.")
    result = subprocess.run(
        [
            node,
            "node_modules/playwright/cli.js",
            "test",
            "e2e/docker-persistence.spec.js",
            "--trace=off",
            "--output=test-results/docker-persistence",
        ],
        cwd=frontend,
        env=environment,
        check=False,
    )
    if result.returncode:
        raise RuntimeError("The browser refresh persistence check failed.")


def run_persistence_check():
    frontend = target.BACKEND.parent / "frontend"
    environment = process_environment(
        target.DEVELOPMENT_DATABASE,
        target.DEVELOPMENT_ROLE,
        SERVE_FRONTEND_URL,
    )
    environment.update(
        {
            "DRYLEAF_PERSISTENCE_EMAIL": "",
            "DRYLEAF_PERSISTENCE_PASSWORD": "",
            "DRYLEAF_PERSISTENCE_PRODUCT": "",
            "PLAYWRIGHT_CHANNEL": os.environ.get("PLAYWRIGHT_CHANNEL", "chrome"),
        }
    )
    api_command = [
        sys.executable,
        "-m",
        "uvicorn",
        "tests.final_integration_api:app",
        "--host",
        target.HOST,
        "--port",
        str(API_PORT),
    ]
    node = shutil.which("node")
    if not node:
        raise RuntimeError("Node.js is required for the persistence check.")
    vite_command = [
        node,
        "node_modules/vite/bin/vite.js",
        "--host",
        target.HOST,
        "--port",
        str(SERVE_FRONTEND_PORT),
        "--strictPort",
    ]
    api = vite = None
    try:
        api, body = start_service(api_command, target.BACKEND, environment, API_URL + "/db-check")
        if json.loads(body) != {
            "status": "connected",
            "database": target.DEVELOPMENT_DATABASE,
        }:
            raise RuntimeError("The persistence smoke test did not connect to the development database.")
        seller, seller_token = register_persistence_account("seller", "seller")
        _, buyer_token = register_persistence_account("buyer", "buyer")
        product_name = "Docker Pantry " + uuid4().hex[:8]
        status, product = api_json(
            "POST",
            "/seller/products",
            payload={
                "name": product_name,
                "description": "Synthetic persistence verification listing",
                "category": "Fruit",
                "pack_size": "100 g",
                "price": "8.25",
                "stock_quantity": 7,
                "origin": "Matara",
            },
            token=seller_token,
        )
        if status != 201 or product.get("price") != "8.25":
            raise RuntimeError("The synthetic USD listing was not created in the development database.")
        product_id = product["id"]
        verify_persistence_records(seller_token, buyer_token, product_name, product_id)
        environment.update(
            {
                "DRYLEAF_PERSISTENCE_EMAIL": seller["email"],
                "DRYLEAF_PERSISTENCE_PASSWORD": seller["password"],
                "DRYLEAF_PERSISTENCE_PRODUCT": product_name,
            }
        )
        vite, _ = start_service(vite_command, frontend, environment, SERVE_FRONTEND_URL)

        persistence_browser_check(frontend, environment)

        stop_process(vite)
        vite, _ = start_service(vite_command, frontend, environment, SERVE_FRONTEND_URL)
        persistence_browser_check(frontend, environment)
        print("Browser refresh and frontend restart preserved the development listing.")

        stop_process(api)
        api, body = start_service(api_command, target.BACKEND, environment, API_URL + "/db-check")
        if json.loads(body) != {
            "status": "connected",
            "database": target.DEVELOPMENT_DATABASE,
        }:
            raise RuntimeError("FastAPI restarted against an unexpected database.")
        verify_persistence_records(seller_token, buyer_token, product_name, product_id)
        persistence_browser_check(frontend, environment)
        print("Backend restart preserved both synthetic accounts and the product.")

        stop_process(vite)
        stop_process(api)
        vite = api = None
        approved_before = target.approved_target()
        target.compose("stop", target.SERVICE)
        target.compose("up", "--detach", "--wait", target.SERVICE, timeout=180)
        wait_for_healthy()
        verify_target()
        approved_after = target.approved_target()
        if (
            approved_after["system_identifier"] != approved_before["system_identifier"]
            or approved_after["container_id"] != approved_before["container_id"]
            or approved_after["volume_created_at"] != approved_before["volume_created_at"]
        ):
            raise RuntimeError("The normal Compose restart changed the approved database identity or volume.")
        api, body = start_service(api_command, target.BACKEND, environment, API_URL + "/db-check")
        if json.loads(body) != {
            "status": "connected",
            "database": target.DEVELOPMENT_DATABASE,
        }:
            raise RuntimeError("FastAPI did not reconnect to the persistent development database.")
        verify_persistence_records(seller_token, buyer_token, product_name, product_id)
        vite, _ = start_service(vite_command, frontend, environment, SERVE_FRONTEND_URL)
        persistence_browser_check(frontend, environment)
        print(
            "Compose stop/start preserved both accounts and the product; "
            "the approved system identifier and named volume were unchanged."
        )
        return 0
    finally:
        if vite is not None:
            stop_process(vite)
        if api is not None:
            stop_process(api)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mode",
        choices=(
            "provision",
            "verify",
            "pytest",
            "browser",
            "serve",
            "persistence",
            "stop",
            "reapprove",
            "approve-new-cluster",
        ),
        required=True,
    )
    args = parser.parse_args()
    sanitize_pg_environment()

    if args.mode == "provision":
        controlled_provision()
        return 0
    if args.mode == "reapprove":
        reapprove_recreated_container()
        return 0
    if args.mode == "approve-new-cluster":
        approve_replacement_cluster()
        return 0
    if args.mode in ("pytest", "browser", "serve", "persistence"):
        ensure_approved_container_running()
    if args.mode in ("verify", "pytest", "browser", "serve", "persistence"):
        verify_target()
    if args.mode == "verify":
        approved = target.approved_target()
        print(
            "Verified PostgreSQL 17.11, system identifier "
            f"{approved['system_identifier']}, loopback endpoint {target.HOST}:{target.PORT}, "
            "and isolated development/integration databases."
        )
        return 0
    if args.mode == "stop":
        target.assert_compose_target(approved=target.approved_target(), require_running=False)
        compose_with_output("stop", target.SERVICE, timeout=60)
        print("PostgreSQL stopped. Its named volume and both databases were retained.")
        return 0
    if args.mode == "pytest":
        return run_backend_tests()
    if args.mode in ("browser", "serve"):
        return run_servers(args.mode)
    if args.mode == "persistence":
        return run_persistence_check()
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("DryLeaf PostgreSQL operation interrupted; the named volume was retained.")
        sys.exit(130)
