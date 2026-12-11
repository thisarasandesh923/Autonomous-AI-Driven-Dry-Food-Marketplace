"""Serve the normal FastAPI app with checked connections in the disposable harness."""

import os

from sqlalchemy import event

from tests.final_postgres import connect
from app.db.database import engine
from app.main import app as app


@event.listens_for(engine, "do_connect")
def use_verified_postgres(_dialect, _record, _args, _params):
    return connect(
        database=os.environ["DB_NAME"],
        role=os.environ["DB_USER"],
        autocommit=False,
    )
