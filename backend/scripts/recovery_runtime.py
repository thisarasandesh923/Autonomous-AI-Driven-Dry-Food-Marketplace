"""Verified loopback services and disposable PostgreSQL schemas for password recovery."""
import argparse
import hmac
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import time
from contextlib import ExitStack, contextmanager
from pathlib import Path
from threading import Event, Thread
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener
from uuid import uuid4

from psycopg import sql

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import password_recovery as setup

BACKEND = setup.BACKEND
FRONTEND = BACKEND.parent / "frontend"
HOST = "127.0.0.1"


def configure(mode: str) -> None:
    for key in list(os.environ):
        if key.upper().startswith(("PG", "SMTP_", "DRYLEAF_", "RECOVERY_", "VITE_", "DB_", "GMAIL_")):
            del os.environ[key]
    state = setup.load_state()
    setup.require(state["ports"] == {"pg": 55433, "smtp": 1025, "mail": 8025}, "Unexpected recovery ports.")
    docker = setup.Docker()
    system_id = docker.system_identifier(docker.resources(state, running=True))
    config = setup.environment_for(mode, state)
    with setup.open_admin(state, system_id, setup.file_text("bootstrap.secret").strip(), mode, read_only=True) as conn:
        setup.verify_migrated(conn, mode)
    key_file = f"{mode}.rate-key"
    if not (setup.ROOT / key_file).exists():
        try:
            setup.write_private(key_file, secrets.token_hex(32))
        except FileExistsError:
            pass
    origin = f"http://{HOST}:{58101 if mode == 'dev' else 58103}"
    os.environ.update(
        {key: value for key, value in config.items() if key.startswith("DB_") or key == "JWT_SECRET_KEY"},
        PYTHON_DOTENV_DISABLED="1", PYTHONDONTWRITEBYTECODE="1",
        DRYLEAF_RECOVERY_MODE=mode, DRYLEAF_RECOVERY_SYSTEM=system_id,
        PASSWORD_RECOVERY_ENABLED="true", RECOVERY_WORKER_ENABLED="true",
        AUTH_RATE_LIMIT_KEY=setup.file_text(key_file).strip(),
        PASSWORD_RESET_FRONTEND_ORIGIN=origin, CORS_ORIGINS=origin,
        SMTP_HOST=HOST, SMTP_PORT="1025", SMTP_SECURITY="none", SMTP_FROM="dryleaf@example.com",
    )
    if mode == "test":
        os.environ.update(DRYLEAF_PG_TARGET="recovery", DRYLEAF_RECOVERY_PG_TESTS="1",
                          DRYLEAF_FINAL_PG_TESTS="1", DRYLEAF_PG_PYTHON=sys.executable)


def test_signing_key() -> str:
    # Separate disposable schemas can reuse numeric user IDs. Don't reuse their JWTs.
    schema = os.environ["DRYLEAF_RECOVERY_SCHEMA"]
    setup.require(os.getenv("DRYLEAF_RECOVERY_MODE") == "test" and
                  re.fullmatch("recovery_run_[0-9a-f]{32}", schema), "Missing isolated test schema.")
    key = setup.environment_for("test", setup.load_state())["JWT_SECRET_KEY"]
    return hmac.digest(key.encode(), schema.encode(), "sha256").hex()


def application_connection(schema=None, *, autocommit=False):
    mode = os.environ["DRYLEAF_RECOVERY_MODE"]
    state = setup.load_state()
    setup.require(mode in setup.DATABASES and state["ports"]["pg"] == 55433, "Invalid recovery runtime.")
    config = setup.environment_for(mode, state)
    setup.require(all(config[k] == os.environ.get(k) for k in ("DB_NAME", "DB_HOST", "DB_USER", "DB_PORT")),
                  "Isolated database configuration mismatch.")
    if mode == "test":
        schema = schema or os.environ.get("DRYLEAF_RECOVERY_SCHEMA", "")
        setup.require(re.fullmatch("recovery_run_[0-9a-f]{32}", schema), "A disposable test schema is required.")
    elif os.getenv("DRYLEAF_GMAIL_DEMO"):
        setup.require(schema is None and not os.getenv("DRYLEAF_PG_TARGET"), "Invalid Gmail target.")
        schema = gmail_schema()
    else:
        setup.require(schema is None and not os.getenv("DRYLEAF_RECOVERY_SCHEMA")
                      and not os.getenv("DRYLEAF_PG_TARGET"), "Unexpected development schema.")
        schema = "public"
    conn = setup.verified_connection(
        HOST, 55433, setup.DATABASES[mode], setup.app_role(mode), config["DB_PASSWORD"], mode, state,
        os.environ["DRYLEAF_RECOVERY_SYSTEM"],
    )
    try:
        conn.execute(sql.SQL("SET search_path TO {}").format(sql.Identifier(schema)))
        setup.require(conn.execute("SELECT current_schema()").fetchone() == (schema,), "Schema mismatch.")
        conn.execute("SET statement_timeout = '20s'")
        conn.autocommit = autocommit
        return conn
    except BaseException:
        conn.close()
        raise


@contextmanager
def temporary_schema(*, bootstrap=True, gmail=False):
    from tests.final_postgres import migrate

    state = setup.load_state()
    mode = "dev" if gmail else "test"
    setup.require(os.getenv("DRYLEAF_RECOVERY_MODE") == mode and state["ports"]["pg"] == 55433,
                  "Unexpected disposable schema target.")
    if gmail:
        setup.require(bootstrap and os.getenv("DRYLEAF_GMAIL_DEMO") == "1" and not os.getenv("DRYLEAF_PG_TARGET"),
                      "Gmail requires explicit development mode.")
    name = ("gmail_demo_" if gmail else "recovery_run_") + uuid4().hex
    schema = sql.Identifier(name)
    role = sql.Identifier(setup.app_role(mode))
    with setup.open_admin(state, os.environ["DRYLEAF_RECOVERY_SYSTEM"],
                          setup.file_text("bootstrap.secret").strip(), mode) as admin:
        admin.execute("SET lock_timeout = '5s'")
        # Only the legacy migration tests need DDL as the app role, confined to their own schema.
        owner = sql.Identifier(setup.owner(mode)) if bootstrap else role
        admin.execute(sql.SQL("CREATE SCHEMA {} AUTHORIZATION {}").format(schema, owner))
        try:
            if bootstrap:
                with admin.transaction():
                    admin.execute(sql.SQL("SET LOCAL search_path TO {}").format(schema))
                    admin.execute(sql.SQL("SET LOCAL ROLE {}").format(owner))
                    migrate(admin, bootstrap=True)
                    admin.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(schema, role))
                    admin.execute(sql.SQL(
                        "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA {} TO {}"
                    ).format(schema, role))
                    admin.execute(sql.SQL("GRANT USAGE ON ALL SEQUENCES IN SCHEMA {} TO {}").format(schema, role))
                    setup.grant_recovery_permissions(admin, setup.app_role(mode), name)
            yield name
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(schema))


def gmail_schema():
    schema = os.getenv("DRYLEAF_RECOVERY_SCHEMA", "")
    setup.require(os.getenv("DRYLEAF_GMAIL_DEMO") == "1" and os.getenv("DRYLEAF_RECOVERY_MODE") == "dev"
                  and not os.getenv("DRYLEAF_PG_TARGET") and not os.getenv("GITHUB_ACTIONS")
                  and not os.getenv("CI") and re.fullmatch("gmail_demo_[0-9a-f]{32}", schema)
                  and os.getenv("DB_NAME") == setup.DATABASES["dev"] and os.getenv("DB_HOST") == HOST
                  and os.getenv("DB_PORT") == "55433" and os.getenv("DB_USER") == setup.app_role("dev")
                  and os.getenv("PASSWORD_RESET_FRONTEND_ORIGIN") == "http://127.0.0.1:58101",
                  "Gmail requires the isolated development demo.")
    return schema


def node_env(api: str, data_mode: str):
    # Keep private application settings entirely out of the frontend server.
    env = {k: v for k, v in os.environ.items()
           if k != "DB_PASSWORD" and not k.upper().startswith(("JWT_", "AUTH_", "SMTP_", "PASSWORD_", "GMAIL_"))}
    return dict(env, VITE_API_URL=api, VITE_DATA_MODE=data_mode, VITE_PASSWORD_RECOVERY_ENABLED="true")


@contextmanager
def service(args, cwd, env, url=None):
    worker = env.get("DRYLEAF_GMAIL_WORKER") == "1"
    process = subprocess.Popen(args, cwd=cwd, env=env, stdout=subprocess.PIPE if worker else None)
    try:
        if worker:
            with process.stdout as output:
                setup.require(output.readline().startswith(b"DryLeaf mail worker ready."),
                              "Gmail worker failed to start. Check configure-gmail settings.")
            print("Gmail demo worker ready. Delivery restricted to the configured account.", flush=True)
        if url:
            browser = build_opener(ProxyHandler({}))
            for _ in range(120):
                if process.poll() is not None:
                    raise setup.SetupError("Local service failed during startup.")
                try:
                    with browser.open(url, timeout=1) as response:
                        if url.endswith("/db-check"):
                            setup.require(json.load(response) == {
                                "status": "connected", "database": os.environ["DB_NAME"],
                            }, "Unexpected application database.")
                        break
                except URLError:
                    time.sleep(0.2)
            else:
                raise setup.SetupError("Local service startup timed out.")
        yield process
    finally:
        if process.poll() is None:
            process.terminate()
        process.wait(timeout=10)


def run_services(action: str):
    api_port = 58100 if action in ("serve", "gmail-demo") else 58102
    # Keep the hosted recovery pair outside Linux's ephemeral client port
    # range after the marketplace browser suite has opened many connections.
    if action == "e2e" and os.getenv("GITHUB_ACTIONS") == "true":
        api_port = 18102
    web_port = api_port + 1
    api = f"http://{HOST}:{api_port}"
    web = f"http://{HOST}:{web_port}"
    if api_port == 18102:
        os.environ.update(PASSWORD_RESET_FRONTEND_ORIGIN=web, CORS_ORIGINS=web)
    for port in (api_port, web_port):
        with socket.socket() as probe:
            try:
                probe.bind((HOST, port))
            except OSError as error:
                raise setup.SetupError(f"Loopback port {port} unavailable (errno {error.errno}).") from None
    node = shutil.which("node")
    setup.require(node, "Node.js is required.")
    # Bypass Windows version-manager shims so terminate() owns the Vite process itself.
    node = subprocess.check_output([node, "-p", "process.execPath"], text=True).strip()
    frontend_env = node_env(api, "demo" if action == "demo-tests" else "api")
    worker_env = os.environ
    if action == "gmail-demo":
        gmail_schema()
        worker_env = {k: v for k, v in os.environ.items() if not k.startswith("SMTP_")}
        worker_env["DRYLEAF_GMAIL_WORKER"] = "1"
    if action == "browser-tests":
        frontend_env["VITE_MARKETPLACE_CURRENCY"] = "USD"
    with ExitStack() as stack:
        processes = []
        if action != "demo-tests":
            processes.append(stack.enter_context(service(
                [sys.executable, "-B", "-m", "uvicorn", "app.main:app", "--host", HOST, "--port", str(api_port),
                 "--no-access-log", "--no-proxy-headers"], BACKEND, os.environ, api + "/db-check",
            )))
            processes.append(stack.enter_context(service(
                [sys.executable, "-B", "-m", "app.core.recovery_mail_worker"], BACKEND,
                worker_env,
            )))
        processes.append(stack.enter_context(service(
            [node, "node_modules/vite/bin/vite.js", "--host", HOST, "--port", str(web_port), "--strictPort"],
            FRONTEND, frontend_env, web,
        )))
        if action in ("e2e", "browser-tests", "demo-tests"):
            env = dict(frontend_env, DRYLEAF_LIVE_API=api if action != "demo-tests" else "",
                       PLAYWRIGHT_CHANNEL=os.getenv("PLAYWRIGHT_CHANNEL", "chrome"))
            if action == "e2e":
                env["DRYLEAF_RECOVERY_ONLY"] = "1"
            args = [node, "node_modules/@playwright/test/cli.js", "test", "--config", "playwright.recovery.config.js"]
            return subprocess.run(args, env=env, cwd=FRONTEND).returncode
        stop = Event()

        def wait_for_enter():
            if sys.stdin.readline():
                stop.set()

        Thread(target=wait_for_enter, daemon=True).start()
        print(f"DryLeaf is ready at {web}/login. Press Enter to stop the app and worker.", flush=True)
        while all(process.poll() is None for process in processes):
            if stop.wait(0.5):
                return 0
        raise setup.SetupError("A recovery service exited unexpectedly.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=(
        "serve", "demo", "test", "e2e", "browser-tests", "demo-tests",
        "gmail-demo", "configure-gmail", "remove-gmail", "ci-recovery",
    ))
    action = parser.parse_args().action
    if action in ("configure-gmail", "remove-gmail", "gmail-demo"):
        from scripts import gmail_demo
        setup.require(not os.getenv("CI") and not os.getenv("GITHUB_ACTIONS"), "Gmail disabled in CI.")
        if action != "gmail-demo":
            return gmail_demo.manage(remove=action == "remove-gmail")
        configure("dev")
        gmail_demo.require_file()
        os.environ["DRYLEAF_GMAIL_DEMO"] = "1"
        with temporary_schema(gmail=True) as name:
            os.environ.update(DRYLEAF_RECOVERY_SCHEMA=name, JWT_SECRET_KEY=secrets.token_hex(32))
            gmail_schema()
            return run_services(action)
    configure("dev" if action == "serve" else "test")
    if action in ("serve", "demo-tests"):
        return run_services(action)
    with temporary_schema() as name:
        os.environ["DRYLEAF_RECOVERY_SCHEMA"] = name
        os.environ["JWT_SECRET_KEY"] = test_signing_key()
        if action in ("test", "ci-recovery"):
            os.environ.pop("CORS_ORIGINS")
            selection = ["tests"] if action == "test" else [
                "--junitxml=.password-recovery/ci-recovery.xml", "tests/test_password_recovery.py",
                "tests/test_password_recovery_migration.py",
            ]
            return subprocess.run([
                sys.executable, "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", "--tb=no", "-rs", *selection,
            ], cwd=BACKEND).returncode
        return run_services(action)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("Recovery services stopped.")
    except setup.SetupError as error:
        sys.exit(str(error))
    except OSError as error:
        sys.exit(f"Recovery runtime OS error (errno {error.errno}). Check service health and permissions.")
    except (ValueError, setup.psycopg.Error) as error:
        sys.exit(f"Local runtime failed ({type(error).__name__}). Check service health and port availability.")
