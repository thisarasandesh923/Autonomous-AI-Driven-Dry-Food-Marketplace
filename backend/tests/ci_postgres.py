"""Provision one inspected ephemeral service, then start its test process."""

import os
import secrets
import subprocess
import sys

from psycopg import sql

from tests import ci_postgres_target as target
from tests.final_postgres import ADMIN_ROLE, APP_ROLE, BACKEND, DATABASE, VERSION, migrate
from tests.postgres_fullstack import run_website, verify_rejected_password


def provision():
    service = target.inspect_service()
    os.environ["DRYLEAF_CI_SYSTEM"] = service.system
    for key in ("DRYLEAF_CI_ADMIN", "DRYLEAF_CI_APP", "DRYLEAF_CI_JWT"):
        secret = secrets.token_urlsafe(48)
        print(f"::add-mask::{secret}", flush=True)
        os.environ[key] = secret

    # The socket accepts the container's postgres OS user via peer auth. The
    # entrypoint's random bootstrap password never enters the test environment.
    bootstrap = sql.SQL("""
        BEGIN;
        SET LOCAL log_min_error_statement = panic;
        DO $identity$
        BEGIN
          IF current_database() <> {db} OR current_user <> 'postgres'
             OR inet_server_addr() IS NOT NULL OR current_setting('port') <> '5432'
             OR current_setting('data_directory') <> {directory}
             OR current_setting('server_version_num') <> {version}
             OR (pg_control_system()).system_identifier::text <> {system}
             OR EXISTS (SELECT FROM pg_hba_file_rules WHERE error IS NOT NULL OR
                        (type = 'local' AND auth_method <> 'peer') OR
                        (type <> 'local' AND auth_method <> 'scram-sha-256')) THEN
            RAISE EXCEPTION 'Unexpected bootstrap identity or authentication rules';
          END IF;
        END $identity$;
        ALTER ROLE postgres PASSWORD NULL;
        CREATE ROLE {app} LOGIN PASSWORD {app_pw};
        CREATE ROLE {admin} LOGIN PASSWORD {admin_pw};
        REVOKE ALL ON DATABASE postgres, template1, {database} FROM PUBLIC;
        REVOKE ALL ON SCHEMA public FROM PUBLIC;
        GRANT CONNECT ON DATABASE {database} TO {app}, {admin};
        GRANT CREATE ON DATABASE {database} TO {admin};
        GRANT USAGE ON SCHEMA public TO {app};
        GRANT USAGE, CREATE ON SCHEMA public TO {admin};
        GRANT {app} TO {admin};
        GRANT pg_read_all_settings TO {app}, {admin};
        GRANT EXECUTE ON FUNCTION pg_catalog.pg_control_system() TO {app}, {admin};
        COMMIT;
    """).format(
        db=sql.Literal(DATABASE), directory=sql.Literal(target.DATA_DIRECTORY),
        version=sql.Literal(VERSION), system=sql.Literal(service.system),
        database=sql.Identifier(DATABASE), admin=sql.Identifier(ADMIN_ROLE), app=sql.Identifier(APP_ROLE),
        app_pw=sql.Literal(target.credential("app.password")),
        admin_pw=sql.Literal(target.credential("admin.password")),
    )
    subprocess.run(
        ["docker", "--host", "unix:///var/run/docker.sock", "exec", "-i", "-u", "postgres",
         service.container, "psql", "-Xqw", "-v", "ON_ERROR_STOP=1", "-h", "/var/run/postgresql",
         "-U", "postgres", "-d", DATABASE, "-f", "-"],
        input=bootstrap.as_string(), text=True, check=True,
    )
    for role in (ADMIN_ROLE, APP_ROLE):
        verify_rejected_password(DATABASE, role)
    with target.connect(role=ADMIN_ROLE) as admin:
        migrate(admin, bootstrap=True)
        admin.execute(sql.SQL("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {}")
                      .format(sql.Identifier(APP_ROLE)))
        admin.execute(sql.SQL("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {}")
                      .format(sql.Identifier(APP_ROLE)))
    with target.connect() as app:
        if app.execute(
            "SELECT rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls, "
            "has_database_privilege(current_database(), 'CREATE'), has_schema_privilege('public', 'CREATE') "
            "FROM pg_roles WHERE rolname = current_user"
        ).fetchone() != (False,) * 7:
            raise RuntimeError("Application role has unexpected privileges")
    print(f"Verified PostgreSQL {VERSION}, database {DATABASE}, restricted roles and all migrations.", flush=True)


def main(mode):
    if mode not in {"postgres-smoke", "postgres", "browser"} or os.environ.get("GITHUB_JOB") != mode:
        raise RuntimeError("Test mode must match the service job")
    provision()
    if mode == "postgres-smoke":
        return 0
    if mode == "browser":
        del os.environ["DRYLEAF_CI_ADMIN"]
        return run_website("browser")
    return subprocess.run(
        [sys.executable, "-B", "-m", "pytest", "-q", "-ra", "-p", "no:cacheprovider",
         "--junitxml=ci-postgres.xml", "tests",
         # These modules use the separately verified recovery Compose instance in this same job.
         "--ignore=tests/test_password_recovery.py", "--ignore=tests/test_password_recovery_migration.py"], cwd=BACKEND,
        env={**os.environ, "DRYLEAF_FINAL_PG_TESTS": "1", "PYTHON_DOTENV_DISABLED": "1"},
    ).returncode


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
