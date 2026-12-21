import os
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import pytest
from sqlalchemy import CheckConstraint, UniqueConstraint, inspect

from tests import final_postgres as target


@pytest.mark.parametrize("field, value", [
    ("system", "unexpected"), ("directory", str(target.ROOT)),
    ("address", "127.0.0.2"), ("port", 5432), ("database", "postgres"),
    ("role", "unexpected"),
])
def test_mismatched_target_is_rejected_before_schema_creation(monkeypatch, field, value):
    monkeypatch.setenv("DRYLEAF_PG_TARGET", "native")
    identity = {
        "database": target.DATABASE, "role": target.ADMIN_ROLE,
        "address": target.HOST, "port": target.PORT, "directory": str(target.CLUSTER),
        "version": target.VERSION, "listener": target.HOST, "system": "expected",
    }
    identity[field] = value
    connection = Mock()
    connection.info = SimpleNamespace(
        host=target.HOST, hostaddr=target.HOST, port=target.PORT,
        dbname=target.DATABASE, user=target.ADMIN_ROLE,
    )
    connection.execute.return_value.fetchone.return_value = tuple(identity.values())
    monkeypatch.setattr(target, "cluster_identifier", lambda: "expected")
    monkeypatch.setattr(target, "credential", lambda _name: "test-value")
    monkeypatch.setattr(target.psycopg, "connect", Mock(return_value=connection))
    with pytest.raises(RuntimeError, match="unexpected PostgreSQL server identity"):
        with target.isolated_schema():
            pytest.fail("The fixture advanced past a mismatched identity")
    connection.close.assert_called_once()
    assert connection.execute.call_count == 1
    assert connection.execute.call_args.args[0].startswith("SELECT ")


@pytest.mark.parametrize("name", ["PGHOSTADDR", "PGPORT", "PGDATABASE", "PGSERVICE", "PGOPTIONS"])
def test_inherited_pg_override_is_rejected_before_connect(monkeypatch, name):
    monkeypatch.setenv("DRYLEAF_PG_TARGET", "native")
    driver = Mock()
    monkeypatch.setattr(target.psycopg, "connect", driver)
    monkeypatch.setenv(name, "unexpected")
    with pytest.raises(RuntimeError, match="inherited PG"):
        target.connect(password="test-value")
    driver.assert_not_called()


def test_changed_server_identity_blocks_schema_cleanup(monkeypatch):
    monkeypatch.setenv("DRYLEAF_PG_TARGET", "native")
    identity = (target.DATABASE, target.ADMIN_ROLE, target.HOST, target.PORT,
                str(target.CLUSTER), target.VERSION, target.HOST, "expected")
    connection, replacement = MagicMock(), Mock()
    for session, result in [(connection, identity), (replacement, (*identity[:-1], "changed"))]:
        session.info = SimpleNamespace(host=target.HOST, hostaddr=target.HOST, port=target.PORT,
                                       dbname=target.DATABASE, user=target.ADMIN_ROLE)
        session.execute.return_value.fetchone.return_value = result
    connection.__enter__.return_value = connection
    monkeypatch.setattr(target, "cluster_identifier", lambda: "expected")
    monkeypatch.setattr(target, "credential", lambda _name: "test-value")
    monkeypatch.setattr(target.psycopg, "connect", Mock(side_effect=[connection, replacement]))
    with pytest.raises(RuntimeError, match="unexpected PostgreSQL server identity"):
        with target.isolated_schema():
            assert connection.execute.call_count == 2
    assert replacement.execute.call_count == 1
    assert replacement.execute.call_args.args[0].startswith("SELECT ")


@pytest.fixture
def approved_postgres():
    if os.getenv("DRYLEAF_FINAL_PG_TESTS") != "1":
        pytest.skip("Use the Final Integration PostgreSQL test runner")


def test_fresh_migrations_match_marketplace_models(approved_postgres):
    from app.models.user import Base
    from app.routers import orders  # noqa: F401 — registers the order model graph

    with target.isolated_engine() as db:
        schema = inspect(db)
        tables = {table.name: table for table in Base.metadata.sorted_tables}
        assert set(schema.get_table_names()) == tables.keys()
        for name, table in tables.items():
            columns = {column["name"]: column for column in schema.get_columns(name)}
            assert columns.keys() == set(table.columns.keys())
            for column in table.columns:
                assert columns[column.name]["nullable"] == column.nullable
                assert columns[column.name]["type"].compile(db.dialect) == column.type.compile(db.dialect)
            assert schema.get_pk_constraint(name)["constrained_columns"] == list(table.primary_key.columns.keys())
            assert {index["name"] for index in schema.get_indexes(name) if not index.get("duplicates_constraint")} == {
                index.name for index in table.indexes
            }
            assert {constraint["name"] for constraint in schema.get_check_constraints(name)} == {
                constraint.name for constraint in table.constraints if isinstance(constraint, CheckConstraint)
            }
            assert {tuple(unique["column_names"]) for unique in schema.get_unique_constraints(name)} == {
                tuple(unique.columns.keys()) for unique in table.constraints if isinstance(unique, UniqueConstraint)
            }
            assert {(tuple(fk["constrained_columns"]), fk["referred_table"], tuple(fk["referred_columns"]))
                    for fk in schema.get_foreign_keys(name)} == {
                (tuple(fk.column_keys), fk.referred_table.name, tuple(element.column.name for element in fk.elements))
                for fk in table.foreign_key_constraints
            }


def test_populated_002_upgrade_preserves_rows(approved_postgres):
    with target.isolated_schema() as schema, target.connect(schema=schema) as conn:
        target.migrate(conn, bootstrap=True, migrations=target.MIGRATIONS[:2])
        conn.execute("INSERT INTO users (name,email,hashed_password,role) VALUES "
                     "('Seller','seller@example.com','unused','seller'), ('Buyer','buyer@example.com','unused','buyer')")
        conn.execute("INSERT INTO products (seller_id,name,description,category,price,pack_size,stock_quantity,origin,is_active) "
                     "VALUES (1,'Dried mango','Example pack','Fruit',12.50,'250 g',6,'Matara',false)")
        conn.execute("INSERT INTO cart_items (buyer_id,product_id,quantity) VALUES (2,1,2)")
        queries = [f"SELECT to_jsonb(row) FROM {table} AS row ORDER BY id" for table in ("users", "products", "cart_items")]
        before = [conn.execute(query).fetchall() for query in queries]
        target.migrate(conn, migrations=target.MIGRATIONS[2:3])
        assert [conn.execute(query).fetchall() for query in queries] == before
        for table in ("orders", "order_fulfillments", "order_items"):
            assert conn.execute(f"SELECT count(*) FROM {table}").fetchone() == (0,)
