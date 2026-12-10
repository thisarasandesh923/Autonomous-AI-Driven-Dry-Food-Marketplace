"""Opt-in concurrency checks using a newly initialized, loopback-only cluster."""

from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import secrets
import socket
import subprocess
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session

from test_cart import app, buyer, dependencies, headers, product, seller, user
from app.models.cart_item import CartItem
from app.models.product import Product
from app.models.user import User


@pytest.fixture
def postgres_cart(tmp_path, monkeypatch):
    binaries = os.environ.get("DRYLEAF_CART_PG_BIN")
    if not binaries:
        pytest.skip("Set DRYLEAF_CART_PG_BIN to the PostgreSQL binaries directory")
    bin_dir = Path(binaries).resolve()
    cluster = tmp_path / "cluster"
    password_file = tmp_path / "password"
    password = secrets.token_hex(32)
    password_file.write_text(password + "\n", encoding="ascii")

    def pg(command, *args):
        program = bin_dir / (command + (".exe" if os.name == "nt" else ""))
        subprocess.run([str(program), *map(str, args)], check=True, timeout=60)

    pg(
        "initdb", "-D", cluster, "-U", "cart_test",
        "--auth=scram-sha-256", f"--pwfile={password_file}",
        "--locale=C", "--encoding=UTF8",
    )
    password_file.unlink()

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    options = f"-h 127.0.0.1 -p {port}"
    if os.name != "nt":
        options += " -k ''"
    pg("pg_ctl", "-D", cluster, "-l", tmp_path / "postgres.log", "-o", options, "-w", "start")
    db = create_engine(
        URL.create("postgresql+psycopg", "cart_test", password, "127.0.0.1", port, "postgres"),
        connect_args={"options": "-c lock_timeout=5000 -c statement_timeout=10000"},
    )
    try:
        with db.begin() as connection:
            directory = connection.scalar(text("SHOW data_directory"))
            assert Path(directory).resolve() == cluster.resolve()
            User.__table__.create(connection)
            migrations = Path(__file__).resolve().parents[1] / "migrations"
            for name in ("001_create_products_and_cart_items.sql", "002_add_product_availability.sql"):
                connection.exec_driver_sql((migrations / name).read_text())
        for module in (dependencies, seller, buyer):
            monkeypatch.setattr(module, "engine", db)
        with TestClient(app) as api:
            yield api, db
    finally:
        db.dispose()
        pg("pg_ctl", "-D", cluster, "-m", "fast", "-w", "stop")


def test_concurrent_adds_serialize_and_preserve_inventory(postgres_cart):
    api, db = postgres_cart
    seller_id = user(db, "seller", 1)
    buyer_id = user(db, "buyer", 1)
    product_id = product(api, seller_id)
    auth = headers(buyer_id)
    start = Barrier(3, timeout=10)

    def add():
        start.wait()
        return api.post(
            "/buyer/cart/items", headers=auth,
            json={"product_id": product_id, "quantity": 2},
        ).status_code

    with ThreadPoolExecutor(max_workers=3) as workers:
        futures = [workers.submit(add) for _ in range(3)]
        assert sorted(future.result(timeout=15) for future in futures) == [201, 201, 409]
    with Session(db) as session:
        item = session.scalars(select(CartItem)).one()
        assert item.quantity == 4
        assert session.get(Product, product_id).stock_quantity == 5


def test_cart_mutations_wait_for_buyer_lock(postgres_cart, monkeypatch):
    api, db = postgres_cart
    seller_id = user(db, "seller", 1)
    buyer_id = user(db, "buyer", 1)
    product_id = product(api, seller_id)
    auth = headers(buyer_id)
    item = api.post(
        "/buyer/cart/items", headers=auth,
        json={"product_id": product_id, "quantity": 2},
    ).json()
    path = f"/buyer/cart/items/{item['id']}"
    acquire = buyer.lock_cart_buyer
    attempted = Barrier(2, timeout=10)

    def signal_lock(session, buyer_id):
        attempted.wait()
        acquire(session, buyer_id)

    monkeypatch.setattr(buyer, "lock_cart_buyer", signal_lock)
    with ThreadPoolExecutor(max_workers=1) as workers:
        with Session(db) as session, session.begin():
            acquire(session, buyer_id)
            future = workers.submit(api.patch, path, headers=auth, json={"quantity": 4})
            attempted.wait()
            # Model checkout clearing the cart after acquiring the agreed lock sequence.
            buyer.lock_cart_product(session, product_id)
            cart_row = session.get(CartItem, item["id"], with_for_update=True)
            session.delete(cart_row)
        assert future.result(timeout=15).status_code == 404
    assert api.get("/buyer/cart", headers=auth).json()["items"] == []
