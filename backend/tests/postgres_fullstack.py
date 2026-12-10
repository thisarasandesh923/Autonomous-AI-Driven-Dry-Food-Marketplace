"""Run the normal app and Playwright against a fresh database in the Stage 03 cluster."""

import argparse
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from urllib.request import urlopen

import psycopg
from psycopg import sql
from sqlalchemy.dialects.postgresql import dialect
from sqlalchemy.schema import CreateTable

BACKEND = Path(__file__).resolve().parents[1]
CLUSTER = BACKEND / ".venv" / "dryleaf-stage03-pg17" / "data"
HOST, DB_PORT, FRONTEND_PORT, API_PORT = "127.0.0.1", 55432, 55173, 8000
DB_USER = "dryleaf_stage03_local"
BASE_DB = "dryleaf_stage06_fullstack"
API_URL = f"http://{HOST}:{API_PORT}"
FRONTEND_URL = f"http://{HOST}:{FRONTEND_PORT}"
TOOL_ENV_KEYS = {
    "PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP",
    "APPDATA", "LOCALAPPDATA", "PROGRAMDATA", "USERPROFILE", "HOME",
    "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMW6432", "CI",
    "PLAYWRIGHT_CHANNEL", "PLAYWRIGHT_BROWSERS_PATH",
}


def clear_libpq_environment():
    # libpq fills omitted connection parameters from PG* variables, not just PGHOST.
    for key in list(os.environ):
        if key.upper().startswith("PG"):
            del os.environ[key]


def tool_environment():
    return {key: value for key, value in os.environ.items() if key.upper() in TOOL_ENV_KEYS}


def verify_dotenv_disabled():
    from dotenv import load_dotenv

    marker = "DRYLEAF_STAGE06_DOTENV_PROBE"
    os.environ.pop(marker, None)
    os.environ["PYTHON_DOTENV_DISABLED"] = "1"
    with tempfile.TemporaryDirectory() as directory:
        probe = Path(directory) / ".env"
        probe.write_text(f"{marker}=loaded\n", encoding="ascii")
        load_dotenv(probe)
    if os.environ.pop(marker, None) is not None:
        raise RuntimeError("Installed python-dotenv does not honor the test harness disable flag")


def connect(database, password):
    return psycopg.connect(
        host=HOST, hostaddr=HOST, port=DB_PORT, dbname=database, user=DB_USER, password=password,
        sslmode="disable", connect_timeout=5, autocommit=True,
        options="-c statement_timeout=15000 -c idle_in_transaction_session_timeout=20000",
    )


def verify(conn, database):
    identity = conn.execute(
        "SELECT current_database(), current_user, host(inet_server_addr()), inet_server_port(), "
        "current_setting('data_directory'), current_setting('server_version_num'), "
        "current_setting('listen_addresses')"
    ).fetchone()
    if (
        identity[:4] != (database, DB_USER, HOST, DB_PORT)
        or Path(identity[4]).resolve() != CLUSTER
        or identity[5:] != ("170011", HOST)
    ):
        raise RuntimeError("Refusing unexpected PostgreSQL target")


def database_probe(mode, product_id):
    database = os.environ.get("DB_NAME", "")
    if not re.fullmatch(r"dryleaf_stage06_fullstack(?:_[a-f0-9]{8})?", database):
        raise RuntimeError("Refusing to inspect a non-Stage-06 database")
    with connect(database, os.environ["DB_PASSWORD"]) as conn, conn.transaction():
        verify(conn, database)
        if mode == "hold":
            row = conn.execute("SELECT id FROM products WHERE id = %s FOR UPDATE", (product_id,)).fetchone()
            if row is None:
                raise RuntimeError("Cannot lock missing test product")
            print("locked", flush=True)
            sys.stdin.read()
            return
        row = conn.execute(
            "SELECT to_jsonb(p) || jsonb_build_object('price', p.price::text) "
            "FROM products p WHERE id = %s", (product_id,),
        ).fetchone()
        print(json.dumps(row[0] if row else None))


def free_ports():
    for port in (DB_PORT, API_PORT, FRONTEND_PORT):
        with socket.socket() as probe:
            if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            probe.bind((HOST, port))


def initialize(password):
    from app.models.user import User

    with connect("postgres", password) as admin:
        verify(admin, "postgres")
        scram = admin.execute(
            "SELECT auth_method FROM pg_hba_file_rules WHERE type LIKE 'host%' "
            "AND address IN ('127.0.0.1', 'all', 'samehost', 'samenet') ORDER BY rule_number"
        ).fetchall()
        if not scram or any(method != ("scram-sha-256",) for method in scram):
            raise RuntimeError("Loopback authentication is not SCRAM-only")
        database = BASE_DB
        while admin.execute("SELECT 1 FROM pg_database WHERE datname=%s", (database,)).fetchone():
            database = f"{BASE_DB}_{secrets.token_hex(4)}"
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(database)))

    with connect(database, password) as conn:
        for ddl in (
            str(CreateTable(User.__table__).compile(dialect=dialect())),
            (BACKEND / "migrations/001_create_products_and_cart_items.sql").read_text(),
            (BACKEND / "migrations/002_add_product_availability.sql").read_text(),
        ):
            with conn.transaction():
                verify(conn, database)
                conn.execute(ddl)
    print(f"Verified PostgreSQL 17.11 at {HOST}:{DB_PORT}; initialized {database}.", flush=True)
    return database


def run_browser(database, password):
    frontend = BACKEND.parent / "frontend"
    env = {
        **tool_environment(), "DB_HOST": HOST, "PGHOSTADDR": HOST,
        "DB_PORT": str(DB_PORT), "DB_USER": DB_USER,
        "DB_NAME": database, "DB_PASSWORD": password, "JWT_SECRET_KEY": secrets.token_urlsafe(48),
        "CORS_ORIGINS": FRONTEND_URL, "VITE_API_URL": API_URL, "VITE_DATA_MODE": "api",
        "DRYLEAF_LIVE_API": API_URL, "DRYLEAF_PG_PYTHON": sys.executable,
        "PYTHONDONTWRITEBYTECODE": "1", "PYTHON_DOTENV_DISABLED": "1",
    }
    command = [sys.executable, "-m", "uvicorn", "app.main:app", "--host", HOST, "--port", str(API_PORT)]
    with subprocess.Popen(command, cwd=BACKEND, env=env) as api:
        try:
            for _ in range(100):
                if api.poll() is not None:
                    raise RuntimeError("FastAPI exited during startup")
                try:
                    with urlopen(f"{API_URL}/db-check", timeout=1) as response:
                        if json.load(response) != {"status": "connected", "database": database}:
                            raise RuntimeError("FastAPI connected to an unexpected database")
                    break
                except OSError:
                    time.sleep(0.1)
            else:
                raise RuntimeError("FastAPI database health check did not become ready")
            print(f"Normal FastAPI entry point verified at {API_URL}/db-check.", flush=True)
            return subprocess.run(
                [shutil.which("node") or "node", "node_modules/playwright/cli.js",
                 "test", "--config", "playwright.postgres.config.js"],
                cwd=frontend, env=env,
            ).returncode
        finally:
            if api.poll() is None:
                api.terminate()
                api.wait(timeout=10)


def run(pg_bin):
    clear_libpq_environment()
    verify_dotenv_disabled()
    # Only a fresh, stopped, repo-local test cluster may be started by this runner.
    if not CLUSTER.is_dir() or CLUSTER.resolve() != CLUSTER or (CLUSTER / "postmaster.pid").exists():
        raise RuntimeError("Expected the stopped Stage 03 cluster at its original directory")
    free_ports()
    postgres, pg_ctl = (str(pg_bin / (name + ".exe")) for name in ("postgres", "pg_ctl"))
    tools = tool_environment()
    version = subprocess.check_output([postgres, "--version"], text=True, env=tools).strip().split()[-1]
    settings = [
        subprocess.check_output([postgres, "-D", str(CLUSTER), "-C", key], text=True, env=tools).strip()
        for key in ("listen_addresses", "port")
    ]
    if version != "17.11" or settings != [HOST, str(DB_PORT)]:
        raise RuntimeError("Unexpected PostgreSQL version or loopback settings")

    password = os.environ.get("DRYLEAF_STAGE06_DB_PASSWORD")
    if not password:
        from getpass import getpass
        password = getpass("Stage 03 PostgreSQL password: ")
    if not password:
        raise RuntimeError("A cluster password is required")
    subprocess.run(
        [pg_ctl, "-D", str(CLUSTER), "-l", str(CLUSTER.parent / "stage06-server.log"), "-w", "start"],
        check=True, env=tools,
    )
    try:
        try:
            with connect("postgres", secrets.token_urlsafe(32)):
                raise RuntimeError("Unexpected successful authentication with an incorrect password")
        except psycopg.OperationalError as error:
            if "password authentication failed" not in str(error):
                raise RuntimeError("Could not verify rejected PostgreSQL authentication") from None
        return run_browser(initialize(password), password)
    finally:
        subprocess.run([pg_ctl, "-D", str(CLUSTER), "-w", "stop"], check=True, env=tools)


@contextmanager
def hostile_loopback_defaults(enabled):
    if not enabled:
        yield
        return

    # A TCP-only sentinel: never accepts credentials or acts as a database.
    decoy = "127.0.0.2"
    with socket.socket() as listener, tempfile.TemporaryDirectory() as directory:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        listener.bind((decoy, DB_PORT))
        listener.listen()
        listener.setblocking(False)
        service = Path(directory) / "pg_service.conf"
        service.write_text(
            f"[decoy]\nhost={decoy}\nhostaddr={decoy}\nport={DB_PORT}\ndbname=decoy\n",
            encoding="ascii",
        )
        overrides = {
            "PGHOST": decoy, "PGHOSTADDR": decoy, "PGPORT": str(DB_PORT),
            "PGDATABASE": "decoy", "PGUSER": "decoy", "PGSERVICE": "decoy",
            "PGSERVICEFILE": str(service), "PGOPTIONS": "-c search_path=decoy",
            "PGPASSFILE": str(Path(directory) / "unused-password-file"),
            "PGPASSWORD": "not-a-real-password", "DB_HOST": decoy,
            "DB_PORT": str(DB_PORT), "DB_NAME": "decoy", "DB_USER": "decoy",
            "DATABASE_URL": f"postgresql://{decoy}:{DB_PORT}/decoy",
            "PYTHON_DOTENV_DISABLED": "0",
        }
        os.environ.update(overrides)
        try:
            yield
        finally:
            try:
                peer, _ = listener.accept()
            except BlockingIOError:
                print("Adversarial check: zero TCP connections reached the loopback decoy.", flush=True)
            else:
                peer.close()
                raise RuntimeError("A database connection reached the loopback decoy")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pg-bin", type=Path)
    parser.add_argument("--check-overrides", action="store_true")
    parser.add_argument("--probe", choices=("read", "hold"))
    parser.add_argument("--product-id", type=int)
    args = parser.parse_args()
    sys.path.insert(0, str(BACKEND))
    if args.probe and args.product_id is not None:
        clear_libpq_environment()
        database_probe(args.probe, args.product_id)
    elif args.pg_bin and not args.probe:
        with hostile_loopback_defaults(args.check_overrides):
            result = run(args.pg_bin.resolve())
        sys.exit(result)
    else:
        parser.error("Provide --pg-bin, or --probe and --product-id from the browser runner.")
