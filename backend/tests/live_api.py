"""Disposable SQLite API for browser and fixture tests."""

import atexit
import os
import secrets
from contextlib import ExitStack, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from sqlalchemy import URL, create_engine, event

os.environ.setdefault("JWT_SECRET_KEY", secrets.token_urlsafe(48))

from app import main
from app.core import dependencies
from app.db import database
from app.models.user import Base
from app.routers import auth, buyer, orders, password_recovery, products, seller


def reject_postgres(*_args):
    raise RuntimeError("The SQLite live fixture cannot access the application PostgreSQL engine")


@contextmanager
def sqlite_api():
    modules = (database, main, dependencies, auth, buyer, orders, password_recovery, products, seller)
    original = [module.engine for module in modules]
    with ExitStack() as guards:
        for engine in set(original):
            # Block before pool checkout, even when an application do_connect
            # listener raises or supplies a connection before other listeners run.
            guards.enter_context(patch.object(engine, "raw_connection", reject_postgres))
            for name in ("do_connect", "checkout"):
                event.listen(engine, name, reject_postgres)
                guards.callback(event.remove, engine, name, reject_postgres)
        with TemporaryDirectory(prefix="dryleaf-integration-") as directory:
            local = create_engine(URL.create("sqlite", database=str(Path(directory) / "fixture.sqlite")))

            @event.listens_for(local, "connect")
            def configure(connection, _record):
                connection.execute("PRAGMA foreign_keys=ON")
                connection.create_function("current_database", 0, lambda: "dryleaf_sqlite_fixture")

            try:
                for module in modules:
                    module.engine = local
                Base.metadata.create_all(local)
                yield main.app, original[0]
            finally:
                for module, engine in zip(modules, original, strict=True):
                    module.engine = engine
                local.dispose()


def __getattr__(name):
    # Uvicorn resolves tests.live_api:app. Importing the fixture in pytest stays inert.
    if name != "app":
        raise AttributeError(name)
    fixture = sqlite_api()
    application, _ = fixture.__enter__()
    atexit.register(fixture.__exit__, None, None, None)
    globals()["app"] = application
    return application
