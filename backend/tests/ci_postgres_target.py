"""Identity checks for one job's disposable GitHub Actions PostgreSQL service."""

import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from functools import lru_cache

import psycopg

from tests.docker_postgres_target import DATA_DIRECTORY, IMAGE, IMAGE_DIGEST
from tests.final_postgres import ADMIN_ROLE, APP_ROLE, DATABASE, HOST, VERSION


@dataclass(frozen=True)
class Service:
    container: str
    port: int
    address: str
    system: str


def runner_context():
    env = os.environ
    if (
        sys.platform != "linux"
        or env.get("RUNNER_OS") != "Linux"
        or env.get("RUNNER_ENVIRONMENT") != "github-hosted"
        or env.get("GITHUB_ACTIONS") != "true"
        or env.get("CI") != "true"
        or env.get("DRYLEAF_PG_TARGET") != "ci"
        or env.get("GITHUB_JOB") not in {"postgres-smoke", "postgres", "browser"}
        or not re.fullmatch(r"[0-9]+", env.get("GITHUB_RUN_ID", ""))
        or not re.fullmatch(r"[0-9]+", env.get("GITHUB_RUN_ATTEMPT", ""))
    ):
        raise RuntimeError("Expected the dedicated GitHub-hosted Linux integration job")
    if any(key.upper().startswith("PG") for key in env):
        raise RuntimeError("Unexpected inherited PG environment configuration")
    return "-".join(env[key] for key in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "GITHUB_JOB"))


def docker(*args):
    # Use only the hosted VM's local Docker daemon. Never inherit a remote context.
    return subprocess.check_output(
        ["docker", "--host", "unix:///var/run/docker.sock", *args], text=True,
    ).strip()


def inspect_service():
    label = runner_context()
    container = os.environ.get("DRYLEAF_SERVICE_ID", "")
    network = os.environ.get("DRYLEAF_SERVICE_NETWORK", "")
    port = os.environ.get("DRYLEAF_SERVICE_PORT", "")
    if not re.fullmatch(r"[a-f0-9]{64}", container) or not network or not port.isdecimal():
        raise RuntimeError("Missing service identity or port")
    if not 1024 <= int(port) <= 65535:
        raise RuntimeError("Invalid service port")
    details, = json.loads(docker("container", "inspect", container))
    config = details["Config"]
    settings = details["NetworkSettings"]
    mappings = settings["Ports"].get("5432/tcp")
    endpoint = settings["Networks"].get(network, {})
    if (
        details["Id"] != container or config["Image"] != IMAGE
        or config["Labels"].get("dryleaf.ci.job") != label
        or details["State"].get("Health", {}).get("Status") != "healthy"
        or not details["State"]["Running"] or details["HostConfig"]["Privileged"]
        or mappings != [{"HostIp": HOST, "HostPort": port}]
        or not endpoint.get("IPAddress")
    ):
        raise RuntimeError("Unexpected PostgreSQL service container identity, health or port")
    if any(mount["Type"] != "tmpfs" for mount in details["Mounts"]):
        raise RuntimeError("PostgreSQL service has persistent or host storage")
    image, = json.loads(docker("image", "inspect", details["Image"]))
    if not any(digest in {"postgres@" + IMAGE_DIGEST, "docker.io/library/postgres@" + IMAGE_DIGEST}
               for digest in image["RepoDigests"]):
        raise RuntimeError("Unreviewed PostgreSQL image")
    if docker("exec", container, "stat", "-f", "-c", "%T", DATA_DIRECTORY) != "tmpfs":
        raise RuntimeError("PostgreSQL data directory must be on temporary storage")
    control = docker("exec", "-u", "postgres", "-e", "LC_ALL=C", container, "pg_controldata", DATA_DIRECTORY)
    match = re.search(r"^Database system identifier:\s+(\d+)$", control, re.MULTILINE)
    if not match:
        raise RuntimeError("Missing container PostgreSQL system identifier")
    return Service(container, int(port), endpoint["IPAddress"], match[1])


@lru_cache(maxsize=1)
def approved_service():
    # A process may reuse its immutable inspection. Every new SQL session must
    # independently match it, including sessions opened for schema teardown.
    service = inspect_service()
    if service.system != os.environ.get("DRYLEAF_CI_SYSTEM"):
        raise RuntimeError("Service does not match the provisioned cluster")
    return service


def credential(name):
    runner_context()
    key = {"app.password": "DRYLEAF_CI_APP", "admin.password": "DRYLEAF_CI_ADMIN",
           "jwt.secret": "DRYLEAF_CI_JWT"}[name]
    return os.environ[key]


def connect(*, database=DATABASE, role=APP_ROLE, schema="public", password=None, autocommit=True):
    runner_context()
    if database != DATABASE or role not in {APP_ROLE, ADMIN_ROLE}:
        raise RuntimeError("Database or role outside the CI target")
    if not re.fullmatch(r"public|integration_[0-9a-f]{32}", schema):
        raise RuntimeError("Unexpected CI schema")
    service = approved_service()
    connection = psycopg.connect(
        host=HOST, hostaddr=HOST, port=service.port, dbname=database, user=role,
        password=password if password is not None else credential(
            "app.password" if role == APP_ROLE else "admin.password"),
        autocommit=autocommit, connect_timeout=5, sslmode="disable", gssencmode="disable",
        options=f"-c search_path={schema},pg_catalog -c statement_timeout=15000",
    )
    try:
        info = connection.info
        if (info.host, info.hostaddr, info.port, info.dbname, info.user) != (
            HOST, HOST, service.port, DATABASE, role,
        ):
            raise RuntimeError("Unexpected CI client identity")
        identity = connection.execute(
            "SELECT pg_catalog.current_database(), current_user, "
            "pg_catalog.host(pg_catalog.inet_server_addr()), pg_catalog.inet_server_port(), "
            "pg_catalog.current_setting('data_directory'), pg_catalog.current_setting('server_version_num'), "
            "(pg_catalog.pg_control_system()).system_identifier::text"
        ).fetchone()
        if identity != (DATABASE, role, service.address, 5432, DATA_DIRECTORY, VERSION, service.system):
            raise RuntimeError("Unexpected CI PostgreSQL server identity")
        if not autocommit:
            connection.rollback()
        return connection
    except BaseException:
        connection.close()
        raise
