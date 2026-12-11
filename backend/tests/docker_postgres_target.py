"""Strict identity checks for the explicitly provisioned Docker PostgreSQL target."""

import json
import os
import re
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

import psycopg
from psycopg import sql
from sqlalchemy import create_engine

BACKEND = Path(__file__).resolve().parents[1]
COMPOSE_FILE = BACKEND / "docker-compose.postgres.yml"
PROJECT = "dryleaf-marketplace-pg"
SERVICE = "postgres"
VOLUME = "dryleaf-marketplace-postgres-data"
IMAGE = (
    "postgres:17.11@sha256:"
    "996e9dc583ba9f0265a2c75547a9c95fb22c251e394749cab205a0a00e1856a1"
)
IMAGE_DIGEST = "sha256:996e9dc583ba9f0265a2c75547a9c95fb22c251e394749cab205a0a00e1856a1"
HOST, PORT, SERVER_PORT, VERSION = "127.0.0.1", 55433, 5432, "170011"
DATABASE = "dryleaf_sprint2_integration"
DEVELOPMENT_DATABASE = "dryleaf_development"
APP_ROLE = "dryleaf_integration_local"
ADMIN_ROLE = "dryleaf_integration_admin"
DEVELOPMENT_ROLE = "dryleaf_development_local"
DATA_DIRECTORY = "/var/lib/postgresql/data"
CONFIG_DIR = Path(os.environ.get("LOCALAPPDATA", "")) / "DryLeaf" / "marketplace-postgres"
APPROVAL_FILE = CONFIG_DIR / "approved-target.json"
SECRETS_FILE = CONFIG_DIR / "credentials.json"


def _read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise RuntimeError("The Docker PostgreSQL target has not been provisioned for this Windows account.") from error


@lru_cache(maxsize=1)
def _verify_config_permissions():
    powershell = shutil.which("powershell.exe") or shutil.which("powershell")
    if not powershell:
        raise RuntimeError("Windows PowerShell is required to verify local PostgreSQL configuration permissions.")
    subprocess.run(
        [
            powershell,
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(BACKEND / "scripts" / "protect_docker_postgres_config.ps1"),
            "-Path",
            str(CONFIG_DIR),
        ],
        check=True,
        timeout=30,
        stdout=subprocess.DEVNULL,
    )


def approved_target():
    _verify_config_permissions()
    return _read_json(APPROVAL_FILE)


def credentials():
    _verify_config_permissions()
    return _read_json(SECRETS_FILE)


def credential(name):
    mapping = {
        "app.password": "application_password",
        "admin.password": "integration_admin_password",
        "dev.password": "development_password",
        "jwt.secret": "jwt_secret",
    }
    try:
        return credentials()[mapping[name]]
    except KeyError as error:
        raise RuntimeError("The requested credential is not part of the Docker target.") from error


def _docker_json(*args):
    result = subprocess.run(
        ["docker", *args], check=True, capture_output=True, text=True, timeout=20
    )
    return json.loads(result.stdout)


def _compose_env():
    env = os.environ.copy()
    for key in list(env):
        if key.upper().startswith("PG"):
            del env[key]
    env["DRYLEAF_PG_BOOTSTRAP_SECRET"] = str(
        CONFIG_DIR.joinpath("postgres_bootstrap_password").resolve()
    ).replace("\\", "/")
    return env


def compose(*args, check=True, timeout=120):
    return subprocess.run(
        [
            "docker",
            "compose",
            "--project-name",
            PROJECT,
            "--file",
            str(COMPOSE_FILE),
            *args,
        ],
        cwd=BACKEND,
        env=_compose_env(),
        check=check,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def assert_compose_target(*, approved=None, require_running=True):
    result = compose("ps", "--all", "--quiet", SERVICE, check=False)
    if result.returncode:
        raise RuntimeError("Cannot inspect the dedicated DryLeaf Compose service.")
    ids = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    if len(ids) != 1:
        raise RuntimeError("Expected exactly one PostgreSQL container in the dedicated Compose project.")

    container = _docker_json("inspect", "--type", "container", ids[0])[0]
    labels = container.get("Config", {}).get("Labels") or {}
    if (
        labels.get("com.docker.compose.project") != PROJECT
        or labels.get("com.docker.compose.service") != SERVICE
        or container.get("Config", {}).get("Image") != IMAGE
        or container.get("HostConfig", {}).get("Privileged") is not False
    ):
        raise RuntimeError("The running PostgreSQL container is not the approved Compose service and image.")

    state = container.get("State", {})
    if require_running and (not state.get("Running") or state.get("Health", {}).get("Status") != "healthy"):
        raise RuntimeError("The dedicated PostgreSQL container is not healthy.")

    if require_running:
        ports = container.get("NetworkSettings", {}).get("Ports", {}).get("5432/tcp") or []
    else:
        ports = container.get("HostConfig", {}).get("PortBindings", {}).get("5432/tcp") or []
    if len(ports) != 1 or ports[0] != {"HostIp": HOST, "HostPort": str(PORT)}:
        raise RuntimeError("The PostgreSQL port is not published exclusively on the approved loopback endpoint.")

    mounts = container.get("Mounts", [])
    data_mounts = [
        mount
        for mount in mounts
        if mount.get("Destination") == DATA_DIRECTORY
        and mount.get("Type") == "volume"
        and mount.get("Name") == VOLUME
        and mount.get("RW") is True
    ]
    secret_mounts = [
        mount
        for mount in mounts
        if mount.get("Destination") == "/run/secrets/postgres_bootstrap_password"
        and mount.get("Type") == "bind"
        and mount.get("RW") is False
    ]
    if len(data_mounts) != 1 or len(secret_mounts) != 1 or len(mounts) != 2:
        raise RuntimeError("The container mounts differ from the approved data volume and read-only bootstrap secret.")

    volume = _docker_json("volume", "inspect", VOLUME)[0]
    volume_labels = volume.get("Labels") or {}
    if (
        volume.get("Name") != VOLUME
        or volume.get("Driver") != "local"
        or volume_labels.get("com.docker.compose.project") != PROJECT
        or volume_labels.get("com.docker.compose.volume") != "postgres_data"
    ):
        raise RuntimeError("The PostgreSQL data volume is not the dedicated local Compose volume.")

    image = _docker_json("image", "inspect", container["Image"])[0]
    repo_digests = image.get("RepoDigests") or []
    if not any(value.endswith("@" + IMAGE_DIGEST) for value in repo_digests):
        raise RuntimeError("The PostgreSQL image digest does not match the reviewed 17.11 image.")

    networks = container.get("NetworkSettings", {}).get("Networks") or {}
    addresses = [network.get("IPAddress") for network in networks.values() if network.get("IPAddress")]
    if require_running and len(addresses) != 1:
        raise RuntimeError("The PostgreSQL container has an unexpected Docker network attachment.")

    found = {
        "container_id": container["Id"],
        "image_id": container["Image"],
        "image_digest": IMAGE_DIGEST,
        "volume_name": volume["Name"],
        "volume_created_at": volume["CreatedAt"],
        "container_ip": addresses[0] if addresses else None,
        "state": state.get("Status"),
        "health": state.get("Health", {}).get("Status"),
    }
    if approved:
        for key in ("container_id", "image_id", "image_digest", "volume_name", "volume_created_at"):
            if approved.get(key) != found[key]:
                raise RuntimeError(
                    f"The approved Docker PostgreSQL {key.replace('_', ' ')} changed; explicit reapproval is required."
                )
    return found


def cluster_identifier():
    return approved_target()["system_identifier"]


def _validate_connection_parameters(host, port, database, role, schema, *, development=False):
    allowed = (
        {(DEVELOPMENT_DATABASE, DEVELOPMENT_ROLE)}
        if development
        else {(DATABASE, APP_ROLE), (DATABASE, ADMIN_ROLE)}
    )
    if (host, port) != (HOST, PORT):
        raise RuntimeError("Refusing unexpected Docker PostgreSQL host or port.")
    if (database, role) not in allowed:
        raise RuntimeError("Refusing a database or role outside the approved Docker PostgreSQL targets.")
    if not re.fullmatch(r"public|integration_[0-9a-f]{32}", schema):
        raise RuntimeError("Refusing an unexpected PostgreSQL schema.")
    if any(key.upper().startswith("PG") for key in os.environ):
        raise RuntimeError("Unexpected inherited PG environment configuration.")


def _connection_identity(connection):
    return connection.execute(
        "SELECT pg_catalog.current_database(), current_user, "
        "pg_catalog.host(pg_catalog.inet_server_addr()), pg_catalog.inet_server_port(), "
        "pg_catalog.current_setting('data_directory'), pg_catalog.current_setting('server_version_num'), "
        "pg_catalog.current_setting('listen_addresses'), "
        "(pg_catalog.pg_control_system()).system_identifier::text"
    ).fetchone()


def verify_connection(connection, database, role, *, container=None, approved=None):
    approved = approved or approved_target()
    container = container or assert_compose_target(approved=approved)
    info = connection.info
    if (info.host, info.hostaddr, info.port, info.dbname, info.user) != (
        HOST,
        HOST,
        PORT,
        database,
        role,
    ):
        raise RuntimeError("Refusing unexpected Docker PostgreSQL client connection parameters.")
    identity = _connection_identity(connection)
    if (
        not identity
        or identity[:4] != (database, role, container["container_ip"], SERVER_PORT)
        or identity[4:] != (DATA_DIRECTORY, VERSION, "*", approved["system_identifier"])
    ):
        raise RuntimeError("Refusing unexpected Docker PostgreSQL server identity.")
    return identity


def _connect(
    *,
    database=DATABASE,
    role=APP_ROLE,
    schema="public",
    password=None,
    autocommit=True,
    host=HOST,
    port=PORT,
    development=False,
):
    _validate_connection_parameters(
        host, port, database, role, schema, development=development
    )
    approved = approved_target()
    container = assert_compose_target(approved=approved)
    default_password = {
        APP_ROLE: "application_password",
        ADMIN_ROLE: "integration_admin_password",
        DEVELOPMENT_ROLE: "development_password",
    }[role]
    connection = psycopg.connect(
        host=host,
        hostaddr=host,
        port=port,
        dbname=database,
        user=role,
        password=password if password is not None else credentials()[default_password],
        connect_timeout=5,
        sslmode="disable",
        gssencmode="disable",
        autocommit=autocommit,
        options=f"-c search_path={schema},pg_catalog -c statement_timeout=15000",
    )
    try:
        verify_connection(
            connection,
            database,
            role,
            container=container,
            approved=approved,
        )
        if not autocommit:
            connection.rollback()
        return connection
    except BaseException:
        connection.close()
        raise


def connect(*, database=DATABASE, role=APP_ROLE, schema="public", password=None, autocommit=True, host=HOST, port=PORT):
    return _connect(
        database=database,
        role=role,
        schema=schema,
        password=password,
        autocommit=autocommit,
        host=host,
        port=port,
    )


def connect_development(*, database=DEVELOPMENT_DATABASE, role=DEVELOPMENT_ROLE, autocommit=True):
    return _connect(
        database=database,
        role=role,
        autocommit=autocommit,
        development=True,
    )


def isolated_schema():
    from contextlib import contextmanager
    from uuid import uuid4

    @contextmanager
    def create_and_drop():
        name = f"integration_{uuid4().hex}"
        with connect(role=ADMIN_ROLE) as conn:
            conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(name)))
            conn.execute(
                sql.SQL("GRANT USAGE, CREATE ON SCHEMA {} TO {}").format(
                    sql.Identifier(name), sql.Identifier(APP_ROLE)
                )
            )
        try:
            yield name
        finally:
            with connect(role=ADMIN_ROLE) as conn:
                conn.execute(
                    sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(name))
                )

    return create_and_drop()


def isolated_engine():
    from contextlib import contextmanager

    @contextmanager
    def create_engine_for_schema():
        with isolated_schema() as schema:
            with connect(schema=schema) as conn:
                from tests.final_postgres import migrate

                migrate(conn, bootstrap=True)
            db = create_engine(
                "postgresql+psycopg://",
                creator=lambda: connect(schema=schema, autocommit=False),
            )
            try:
                yield db
            finally:
                db.dispose()

    return create_engine_for_schema()
