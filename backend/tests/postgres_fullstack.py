"""Run isolated PostgreSQL and live browser tests for Final Integration."""

import argparse
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from threading import Event, Thread
from urllib.request import urlopen

import jwt
import psycopg
from psycopg import sql

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests.final_postgres import (
    ADMIN_ROLE, APP_ROLE, BACKEND, BIN, CLUSTER, DATABASE, HOST, PORT, ROOT,
    clear_pg_environment, cluster_identifier, connect, credential, migrate,
)

API_PORT, FRONTEND_PORT = 8000, 55173
API_URL = f"http://{HOST}:{API_PORT}"
FRONTEND_URL = f"http://{HOST}:{FRONTEND_PORT}"
# Audited SCRAM-only HBA for the existing Final Integration cluster.
APPROVED_HBA_SHA256 = "ef22bb9557eb84f3dbedbb3219120ee95028fc7ada5f1d2fcc16d7f05d41eabf"
TOOL_ENV_KEYS = {
    "PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP",
    "APPDATA", "LOCALAPPDATA", "PROGRAMDATA", "USERPROFILE", "HOME",
    "PROGRAMFILES", "PROGRAMFILES(X86)", "CI", "PLAYWRIGHT_CHANNEL",
    "PLAYWRIGHT_BROWSERS_PATH",
}


def tool_environment():
    return {key: value for key, value in os.environ.items() if key.upper() in TOOL_ENV_KEYS}


def admin_connect(database):
    return connect(database=database, role=ADMIN_ROLE, password=credential("admin.password"))


def verify_rejected_password(database, role):
    try:
        with connect(database=database, role=role, password=secrets.token_urlsafe(32)):
            raise RuntimeError("PostgreSQL unexpectedly accepted an incorrect password")
    except psycopg.errors.InvalidPassword:
        pass
    except psycopg.OperationalError as error:
        if "password authentication failed" not in str(error):
            raise


def verify_serve_hba(path):
    hba = CLUSTER / "pg_hba.conf"
    if Path(path).resolve() != hba or sha256(hba.read_bytes()).hexdigest() != APPROVED_HBA_SHA256:
        raise RuntimeError("The Final Integration HBA no longer matches the approved SCRAM configuration")


def initialize_database():
    verify_rejected_password("postgres", ADMIN_ROLE)
    with admin_connect("postgres") as admin:
        hba = admin.execute(
            "SELECT type, address, auth_method, error FROM pg_hba_file_rules ORDER BY rule_number"
        ).fetchall()
        if not any(kind == "host" and address == HOST for kind, address, _, _ in hba) or any(
            error or method != "scram-sha-256" or (kind != "local" and (kind != "host" or address not in (HOST, "::1")))
            for kind, address, method, error in hba
        ):
            raise RuntimeError("The Final Integration cluster requires loopback-only SCRAM rules")
        has_db = admin.execute("SELECT 1 FROM pg_database WHERE datname = %s", (DATABASE,)).fetchone()
        has_role = admin.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (APP_ROLE,)).fetchone()
        if bool(has_db) != bool(has_role):
            raise RuntimeError("The target has incomplete provisioning. Inspect it before retrying.")
        if not has_db:
            verifier = admin.pgconn.encrypt_password(
                credential("app.password").encode("ascii"), APP_ROLE.encode("ascii"), b"scram-sha-256",
            ).decode("ascii")
            admin.execute(sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(sql.Identifier(APP_ROLE), sql.Literal(verifier)))
            admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(DATABASE)))

    role = sql.Identifier(APP_ROLE)
    with admin_connect(DATABASE) as admin:
        if not has_db:
            admin.execute(sql.SQL("GRANT pg_read_all_settings TO {}").format(role))
            admin.execute(sql.SQL("GRANT EXECUTE ON FUNCTION pg_catalog.pg_control_system() TO {}").format(role))
            admin.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(role))
            migrate(admin, bootstrap=True)
            admin.execute(sql.SQL("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {}").format(role))
            admin.execute(sql.SQL("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {}").format(role))


def verify_database(*, manual=False):
    with connect() as app:
        if manual:
            verify_serve_hba(app.execute("SHOW hba_file").fetchone()[0])
        privileges = app.execute(
            "SELECT rolsuper, rolcreatedb, rolcreaterole, "
            "has_database_privilege(current_database(), 'CREATE'), "
            "has_schema_privilege('public', 'CREATE') FROM pg_roles WHERE rolname = current_user"
        ).fetchone()
        if privileges != (False,) * 5:
            raise RuntimeError("The application role has unexpected provisioning privileges")
        tables = app.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'"
        ).fetchall()
        expected = {"users", "products", "cart_items", "orders", "order_fulfillments", "order_items",
                    "password_reset_tokens", "auth_rate_limits", "auth_mail_jobs"}
        if {name for (name,) in tables} != expected:
            raise RuntimeError("The verified database does not have the complete marketplace schema")
    print(f"Verified PostgreSQL system {cluster_identifier()} at {HOST}:{PORT}, database {DATABASE}, role {APP_ROLE}.", flush=True)


def probe(mode, identifier):
    if mode == "expired-token":
        print(jwt.encode({"sub": str(identifier), "exp": int(time.time()) - 60, "ver": 0},
                         credential("jwt.secret"), algorithm="HS256"))
        return
    with connect() as conn, conn.transaction():
        if mode == "hold":
            if not conn.execute("SELECT id FROM products WHERE id = %s FOR UPDATE", (identifier,)).fetchone():
                raise RuntimeError("Cannot lock missing test product")
            print("locked", flush=True)
            sys.stdin.read()
            return
        if mode == "order":
            row = conn.execute(
                "SELECT jsonb_build_object('total_price', o.total_price::text, 'currency', o.currency, "
                "'payment_status', o.payment_status, 'cart_count', (SELECT count(*) FROM cart_items WHERE buyer_id=o.buyer_id), "
                "'fulfillment_count', count(DISTINCT f.id), 'item_count', count(i.id), "
                "'quantity', sum(i.quantity), 'stock_quantity', min(p.stock_quantity)) "
                "FROM orders o JOIN order_fulfillments f ON f.order_id=o.id JOIN order_items i ON i.fulfillment_id=f.id "
                "JOIN products p ON p.id=i.product_id WHERE o.id=%s GROUP BY o.id", (identifier,),
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT to_jsonb(p) || jsonb_build_object('price', p.price::text) FROM products p WHERE id=%s",
                (identifier,),
            ).fetchone()
        print(json.dumps(row[0] if row else None))


@contextmanager
def service(command, directory, environment, health_url):
    with subprocess.Popen(command, cwd=directory, env=environment, stdin=subprocess.DEVNULL) as process:
        try:
            for _ in range(100):
                if process.poll() is not None:
                    raise RuntimeError(f"The server for {health_url} exited during startup")
                try:
                    with urlopen(health_url, timeout=1) as response:
                        readiness = response.read()
                    break
                except OSError:
                    time.sleep(0.1)
            else:
                raise RuntimeError(f"The server for {health_url} did not become ready")
            yield process, readiness
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=10)


def run_website(mode):
    frontend = BACKEND.parent / "frontend"
    common = {**tool_environment(), "PYTHONDONTWRITEBYTECODE": "1", "PYTHON_DOTENV_DISABLED": "1"}
    ci = os.getenv("DRYLEAF_PG_TARGET") == "ci"
    checked_env = {}
    port = PORT
    if ci:
        from tests.ci_postgres_target import approved_service

        port = approved_service().port
        keys = ("GITHUB_ACTIONS", "RUNNER_ENVIRONMENT", "RUNNER_OS", "GITHUB_JOB", "GITHUB_RUN_ID",
                "GITHUB_RUN_ATTEMPT", "DRYLEAF_PG_TARGET", "DRYLEAF_CI_SYSTEM", "DRYLEAF_CI_APP",
                "DRYLEAF_CI_JWT", "DRYLEAF_SERVICE_ID", "DRYLEAF_SERVICE_PORT", "DRYLEAF_SERVICE_NETWORK")
        checked_env = {key: os.environ[key] for key in keys}
    api_env = {
        **common, **checked_env, "DB_HOST": HOST, "DB_PORT": str(port), "DB_USER": APP_ROLE, "DB_NAME": DATABASE,
        "JWT_SECRET_KEY": credential("jwt.secret"), "CORS_ORIGINS": FRONTEND_URL,
    }
    browser_env = {
        **common, "VITE_API_URL": API_URL, "VITE_DATA_MODE": "api", "VITE_MARKETPLACE_CURRENCY": "USD",
        "DRYLEAF_LIVE_API": API_URL, "DRYLEAF_PG_PYTHON": sys.executable, "DRYLEAF_PG_DATABASE": DATABASE,
    }
    node = shutil.which("node") or "node"
    api_command = [sys.executable, "-m", "uvicorn", "tests.final_integration_api:app", "--host", HOST, "--port", str(API_PORT)]
    vite_command = [node, "node_modules/vite/bin/vite.js", "--host", HOST, "--port", str(FRONTEND_PORT), "--strictPort"]
    with service(api_command, BACKEND, api_env, f"{API_URL}/db-check") as (api, response):
        if json.loads(response) != {"status": "connected", "database": DATABASE}:
            raise RuntimeError("FastAPI connected to an unexpected database")
        with service(vite_command, frontend, browser_env, FRONTEND_URL) as (vite, _):
            if mode == "serve":
                stop = Event()

                def wait_for_input():
                    sys.stdin.readline()
                    stop.set()

                Thread(target=wait_for_input, daemon=True).start()
                print(f"DryLeaf is ready at {FRONTEND_URL}. Press Enter to stop.", flush=True)
                while api.poll() is None and vite.poll() is None:
                    if stop.wait(0.25):
                        return 0
                raise RuntimeError("A DryLeaf server stopped unexpectedly")
            command = [node, "node_modules/playwright/cli.js", "test", "--config", "playwright.postgres.config.js"]
            probe_env = {**browser_env, **checked_env}
            if ci:
                command.extend(["--reporter=list,junit", "--forbid-only"])
                probe_env["PLAYWRIGHT_JUNIT_OUTPUT_FILE"] = str(frontend / "ci-browser.xml")
            return subprocess.run(
                command, cwd=frontend, env=probe_env,
            ).returncode


def run(mode):
    cluster_identifier()
    if (CLUSTER / "postmaster.pid").exists():
        raise RuntimeError("Expected the stopped Final Integration cluster")
    for port in (PORT, API_PORT, FRONTEND_PORT) if mode != "pytest" else (PORT,):
        with socket.socket() as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            sock.bind((HOST, port))
    tools = tool_environment()
    if mode == "serve":
        configured_hba = subprocess.check_output(
            [str(BIN / "postgres.exe"), "-D", str(CLUSTER), "-C", "hba_file"], env=tools, text=True,
        ).strip()
        verify_serve_hba(configured_hba)
    with (ROOT / "postgres.log").open("ab") as log, subprocess.Popen(
        [str(BIN / "postgres.exe"), "-D", str(CLUSTER), "-h", HOST, "-p", str(PORT)],
        env=tools, stdout=log, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW,
    ) as server:
        pid_file = CLUSTER / "postmaster.pid"
        try:
            for _ in range(100):
                if server.poll() is not None:
                    raise RuntimeError("Final Integration PostgreSQL exited during startup")
                if pid_file.is_file():
                    status = pid_file.read_text(encoding="utf-8").splitlines()
                    if len(status) >= 8 and status[0] == str(server.pid) and status[7].strip() == "ready":
                        break
                time.sleep(0.1)
            else:
                raise RuntimeError("Final Integration PostgreSQL did not become ready")
            if mode == "serve":
                verify_rejected_password(DATABASE, APP_ROLE)
                verify_database(manual=True)
            else:
                initialize_database()
                verify_database()
            if mode == "pytest":
                return subprocess.run(
                    [sys.executable, "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"], cwd=BACKEND,
                    env={**tools, "DRYLEAF_FINAL_PG_TESTS": "1", "PYTHON_DOTENV_DISABLED": "1", "PYTHONDONTWRITEBYTECODE": "1"},
                ).returncode
            return run_website(mode)
        finally:
            if server.poll() is None:
                if pid_file.is_file() and pid_file.read_text(encoding="utf-8").splitlines()[:1] == [str(server.pid)]:
                    subprocess.run([str(BIN / "pg_ctl.exe"), "-D", str(CLUSTER), "-w", "stop"], check=True, env=tools)
                else:
                    server.terminate()
                server.wait(timeout=10)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("pytest", "browser", "serve"), default="browser")
    parser.add_argument("--probe", choices=("read", "hold", "order", "expired-token"))
    parser.add_argument("--product-id", type=int)
    args = parser.parse_args()
    clear_pg_environment()
    os.environ["PYTHON_DOTENV_DISABLED"] = "1"
    if args.probe:
        if args.product_id is None:
            parser.error("Probe requires an identifier")
        probe(args.probe, args.product_id)
    else:
        try:
            sys.exit(run(args.mode))
        except KeyboardInterrupt:
            print("DryLeaf runner stopped.", flush=True)
