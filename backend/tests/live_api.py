"""Disposable SQLite API for browser and fixture tests."""

import atexit
import os
import secrets
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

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
    guarded = set(original)
    for engine in guarded:
        event.listen(engine, "do_connect", reject_postgres)
        event.listen(engine, "checkout", reject_postgres)
    try:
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
    finally:
        for engine in guarded:
            event.remove(engine, "do_connect", reject_postgres)
            event.remove(engine, "checkout", reject_postgres)


def __getattr__(name):
    # Uvicorn resolves tests.live_api:app. Importing the fixture in pytest stays inert.
    if name != "app":
        raise AttributeError(name)
    fixture = sqlite_api()
    application, _ = fixture.__enter__()
    atexit.register(fixture.__exit__, None, None, None)
    globals()["app"] = application
    return application
