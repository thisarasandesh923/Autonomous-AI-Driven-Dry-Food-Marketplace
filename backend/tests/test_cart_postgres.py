"""Cart concurrency checks against the approved Final Integration cluster."""

from concurrent.futures import ThreadPoolExecutor
import os
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from test_cart import app, buyer, dependencies, headers, product, seller, user
from app.models.cart_item import CartItem
from app.models.product import Product
from tests.final_postgres import isolated_engine


@pytest.fixture
def postgres_cart(monkeypatch):
    if os.getenv("DRYLEAF_FINAL_PG_TESTS") != "1":
        pytest.skip("Use the Final Integration PostgreSQL test runner")
    with isolated_engine() as db:
        for module in (dependencies, seller, buyer):
            monkeypatch.setattr(module, "engine", db)
        with TestClient(app) as api:
            yield api, db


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
