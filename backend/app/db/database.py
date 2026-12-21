
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import URL

# Load database settings from .env file
if not os.getenv("DRYLEAF_RECOVERY_MODE"):
    load_dotenv(Path(__file__).resolve().parents[2] / ".env")

# PostgreSQL connection settings
DATABASE_URL = URL.create(
    "postgresql+psycopg",
    username=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    host=os.getenv("DB_HOST", "localhost"),
    port=int(os.getenv("DB_PORT", "5432")),
    database=os.getenv("DB_NAME")
)

# Create database engine
engine = create_engine(DATABASE_URL, hide_parameters=True)


@event.listens_for(engine, "do_connect")
def guard_local_database(dialect, record, args, params):
    if DATABASE_URL.database == "dryleaf_db" or (
        DATABASE_URL.host in {"localhost", "127.0.0.1", "::1"} and DATABASE_URL.port == 5432
    ):
        raise RuntimeError("Protected database. Use the isolated recovery runner.")
    if os.getenv("DRYLEAF_RECOVERY_MODE") or DATABASE_URL.database in {
        "dryleaf_forgot_password_dev", "dryleaf_forgot_password_test",
    }:
        from scripts.recovery_runtime import application_connection

        return application_connection()

# Test connection
if __name__ == "__main__":
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        print("PostgreSQL connected successfully!")
    except Exception:
        print("Database connection failed.")
