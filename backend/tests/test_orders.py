"""Orders API tests. Set DRYLEAF_ORDERS_TEST_DSN to also run against isolated PostgreSQL."""

import os
import re
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
from time import monotonic, sleep
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

os.environ.setdefault("JWT_SECRET_KEY", "isolated-test-secret-at-least-32-characters")

from app.core import dependencies
from app.main import app
from app.models.cart_item import CartItem
from app.models.order import Order
from app.models.order_fulfillment import OrderFulfillment
from app.models.order_item import OrderItem
from app.models.product import Product
from app.models.user import Base, User
from app.routers import buyer, orders, seller
from test_cart import headers, product, user


MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"
BODY = {
    "delivery": {
        "recipient_name": "Test Recipient",
        "phone": "0771234567",
        "address_line_1": "Test address",
        "city": "Matara",
        "postal_code": "81000",
        "country": "Sri Lanka",
    },
    "payment_method": "TEST_PAYMENT",
}


@pytest.fixture
def postgres():
    dsn = os.environ.get("DRYLEAF_ORDERS_TEST_DSN")
    if not dsn:
        pytest.skip("Set DRYLEAF_ORDERS_TEST_DSN for PostgreSQL coverage")
    url = make_url(dsn)
    if (
        url.drivername != "postgresql+psycopg"
        or url.host != "127.0.0.1"
        or not url.port
        or not re.fullmatch(r"dryleaf_orders_test(?:_[a-z0-9]+)?", url.database or "")
        or url.query
    ):
        pytest.fail("Use a dedicated loopback dryleaf_orders_test database with an explicit port")

    schema = f"orders_test_{uuid4().hex}"
    admin = create_engine(url, connect_args={"hostaddr": url.host})
    with admin.begin() as conn:
        assert conn.scalar(text("SELECT current_database()")) == url.database
        conn.exec_driver_sql(f"CREATE SCHEMA {schema}")

    db = create_engine(url, connect_args={
        "hostaddr": url.host,
        "options": f"-c search_path={schema},pg_catalog -c statement_timeout=12000",
        "application_name": schema,
    })
    try:
        with db.begin() as conn:
            User.__table__.create(conn)
            for migration in sorted(MIGRATIONS.glob("00[1-3]_*.sql")):
                conn.exec_driver_sql(migration.read_text(encoding="utf-8"))
        yield db
    finally:
        db.dispose()
        with admin.begin() as conn:
            conn.exec_driver_sql(f"DROP SCHEMA {schema} CASCADE")
        admin.dispose()


@pytest.fixture(params=["sqlite", "postgres"])
def orders_db(request):
    if request.param == "postgres":
        yield request.getfixturevalue("postgres")
        return

    db = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    with db.begin() as conn:
        conn.exec_driver_sql("PRAGMA foreign_keys=ON")
        Base.metadata.create_all(conn)
    try:
        yield db
    finally:
        db.dispose()


def order_client(db, monkeypatch):
    for module in (dependencies, buyer, orders, seller):
        monkeypatch.setattr(module, "engine", db)
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def shop(orders_db, monkeypatch):
    with order_client(orders_db, monkeypatch) as api:
        yield api, orders_db


@pytest.fixture
def pg_shop(postgres, monkeypatch):
    with order_client(postgres, monkeypatch) as api:
        yield api, postgres


def add(api, buyer_id, product_id, quantity):
    return api.post("/buyer/cart/items", json={"product_id": product_id, "quantity": quantity}, headers=headers(buyer_id))


def place(api, buyer_id, key="checkout-1", body=BODY):
    return api.post("/buyer/orders", json=body, headers={**headers(buyer_id), "Idempotency-Key": key})


def change(api, seller_id, fulfillment_id, status):
    return api.patch(f"/seller/orders/{fulfillment_id}/status", json={"status": status}, headers=headers(seller_id))


def count(session, model):
    return session.scalar(select(func.count()).select_from(model))


def test_multiseller_checkout_replay_and_owner_scope(shop):
    api, db = shop
    buyer_id, other_buyer = (user(db, "buyer", index) for index in (1, 2))
    sellers = [user(db, "seller", index) for index in (1, 2)]
    cinnamon = product(api, sellers[0])
    mango = product(api, sellers[1], name="Dried Mango", price="6.15")
    assert add(api, buyer_id, cinnamon, 2).status_code == 201
    assert add(api, buyer_id, mango, 1).status_code == 201

    created = place(api, buyer_id)
    assert created.status_code == 201, created.text
    order = created.json()
    assert (order["total_price"], order["currency"], order["status"], order["payment_status"]) == (
        "31.15", "USD", "PENDING", "NOT_PAID",
    )
    assert [(fulfillment["seller_id"], fulfillment["subtotal"]) for fulfillment in order["fulfillments"]] == [
        (sellers[0], "25.00"), (sellers[1], "6.15"),
    ]
    assert api.get("/buyer/cart", headers=headers(buyer_id)).json()["items"] == []
    with Session(db) as session:
        assert [session.get(Product, pid).stock_quantity for pid in (cinnamon, mango)] == [3, 4]

    normalized_retry = deepcopy(BODY)
    normalized_retry["delivery"].update(city=" Matara ", address_line_2="  ")
    assert place(api, buyer_id, body=normalized_retry).json() == order
    normalized_retry["delivery"]["city"] = "Galle"
    assert place(api, buyer_id, body=normalized_retry).status_code == 409

    assert add(api, other_buyer, mango, 1).status_code == 201
    second = place(api, other_buyer)
    assert second.status_code == 201 and second.json()["id"] != order["id"]
    assert api.get(f"/buyer/orders/{order['id']}", headers=headers(other_buyer)).status_code == 404
    assert api.get("/buyer/orders", headers=headers(buyer_id)).json()["total"] == 1

    owned, foreign = order["fulfillments"]
    response = api.get("/seller/orders?status=PENDING&page_size=1", headers=headers(sellers[0])).json()
    assert response["total"] == 1
    assert [item["product_id"] for item in response["items"][0]["items"]] == [cinnamon]
    assert "delivery" not in response["items"][0]
    assert api.get(f"/seller/orders/{foreign['id']}", headers=headers(sellers[0])).status_code == 404
    assert change(api, sellers[0], foreign["id"], "CANCELLED").status_code == 404
    detail = api.get(f"/seller/orders/{owned['id']}", headers=headers(sellers[0])).json()
    assert detail["delivery"]["recipient_name"] == "Test Recipient"
    assert "total_price" not in detail

    assert api.patch(
        f"/seller/products/{cinnamon}", json={"name": "New listing name", "price": "35.00"},
        headers=headers(sellers[0]),
    ).status_code == 200
    history = api.get(f"/buyer/orders/{order['id']}", headers=headers(buyer_id)).json()
    assert history["fulfillments"][0]["items"][0]["unit_price"] == "12.50"
    assert history["product_names"] == ["Ceylon Cinnamon Quills", "Dried Mango"]


def test_validation_and_stock_conflicts_preserve_cart(shop):
    api, db = shop
    buyer_id, seller_id = user(db, "buyer", 1), user(db, "seller", 1)
    pid = product(api, seller_id, stock=4)
    assert api.post("/buyer/orders", json=BODY, headers={"Idempotency-Key": "key"}).status_code == 401
    assert place(api, seller_id).status_code == 403
    assert api.get("/seller/orders", headers=headers(buyer_id)).status_code == 403
    assert api.post("/buyer/orders", json=BODY, headers=headers(buyer_id)).status_code == 422
    assert place(api, buyer_id, key=" ").status_code == 422
    assert place(api, buyer_id, body={**BODY, "total_price": "0.01"}).status_code == 422
    missing_city = deepcopy(BODY)
    missing_city["delivery"]["city"] = " "
    assert place(api, buyer_id, body=missing_city).status_code == 422
    assert place(api, buyer_id).status_code == 409

    assert add(api, buyer_id, pid, 4).status_code == 201
    with Session(db) as session, session.begin():
        session.get(Product, pid).stock_quantity = 3
    assert "Insufficient stock" in place(api, buyer_id).json()["detail"]
    assert api.patch(
        f"/seller/products/{pid}/availability", json={"is_active": False}, headers=headers(seller_id),
    ).status_code == 200
    assert "unavailable" in place(api, buyer_id).json()["detail"]
    with Session(db) as session:
        assert session.get(Product, pid).stock_quantity == 3
        assert session.scalar(select(CartItem.quantity)) == 4
        assert count(session, Order) == 0


def test_replay_only_does_not_checkout_a_new_cart(shop):
    api, db = shop
    buyer_id, seller_id = user(db, "buyer", 1), user(db, "seller", 1)
    first = product(api, seller_id)
    second = product(api, seller_id, name="Dried Mango")
    assert add(api, buyer_id, first, 1).status_code == 201
    replay_headers = {
        **headers(buyer_id),
        "Idempotency-Key": "checkout-1",
        "Idempotency-Replay-Only": "true",
    }
    assert api.post("/buyer/orders", json=BODY, headers=replay_headers).status_code == 404
    order = place(api, buyer_id).json()
    assert add(api, buyer_id, second, 1).status_code == 201
    replay = api.post("/buyer/orders", json=BODY, headers=replay_headers)
    assert replay.status_code == 201
    assert replay.json()["id"] == order["id"]
    with Session(db) as session:
        assert count(session, Order) == 1
        assert session.scalar(select(CartItem.product_id)) == second
        assert session.get(Product, second).stock_quantity == 5


def test_checkout_rolls_back_flushed_changes_on_failure(shop):
    api, db = shop
    buyer_id, seller_id = user(db, "buyer", 1), user(db, "seller", 1)
    pid = product(api, seller_id, stock=4)
    assert add(api, buyer_id, pid, 2).status_code == 201

    if db.dialect.name == "postgresql":
        with db.begin() as conn:
            conn.exec_driver_sql("""
                CREATE FUNCTION fail_order_commit() RETURNS trigger LANGUAGE plpgsql AS
                $$ BEGIN RAISE EXCEPTION 'test commit failure'; END; $$
            """)
            conn.exec_driver_sql("""
                CREATE CONSTRAINT TRIGGER fail_order_commit AFTER INSERT ON orders
                DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION fail_order_commit()
            """)
    else:
        def fail_cart_delete(_connection, _cursor, statement, parameters, _context, _many):
            if statement.startswith("DELETE FROM cart_items"):
                raise IntegrityError(statement, parameters, RuntimeError("test write failure"))

        event.listen(db, "before_cursor_execute", fail_cart_delete)

    assert place(api, buyer_id).status_code == 500
    with Session(db) as session:
        assert [count(session, model) for model in (Order, OrderFulfillment, OrderItem)] == [0, 0, 0]
        assert session.get(Product, pid).stock_quantity == 4
        assert session.scalar(select(CartItem.quantity)) == 2

    if db.dialect.name == "postgresql":
        with db.begin() as conn:
            conn.exec_driver_sql("DROP TRIGGER fail_order_commit ON orders")
    else:
        event.remove(db, "before_cursor_execute", fail_cart_delete)
    assert place(api, buyer_id).status_code == 201


def test_status_and_cancellation_preserve_original_totals(shop):
    api, db = shop
    buyer_id = user(db, "buyer", 1)
    seller_a, seller_b = user(db, "seller", 1), user(db, "seller", 2)
    pid_a, pid_b = product(api, seller_a), product(api, seller_b)
    for pid in (pid_a, pid_b):
        assert add(api, buyer_id, pid, 2).status_code == 201
    order = place(api, buyer_id).json()
    first, second = [fulfillment["id"] for fulfillment in order["fulfillments"]]

    def get_order():
        return api.get(f"/buyer/orders/{order['id']}", headers=headers(buyer_id)).json()

    assert change(api, seller_a, first, "SHIPPED").status_code == 409
    assert change(api, seller_a, first, "CONFIRMED").status_code == 200
    assert get_order()["status"] == "PROCESSING"
    assert change(api, seller_b, second, "CONFIRMED").status_code == 200
    assert get_order()["status"] == "CONFIRMED"
    cancelled = change(api, seller_b, second, "CANCELLED")
    assert cancelled.status_code == 200 and cancelled.json()["cancelled_at"]
    assert change(api, seller_b, second, "CANCELLED").status_code == 409
    for next_status in ("PROCESSING", "SHIPPED", "DELIVERED"):
        assert change(api, seller_a, first, next_status).status_code == 200
    assert change(api, seller_a, first, "CANCELLED").status_code == 409
    final = get_order()
    assert final["status"] == "PARTIALLY_CANCELLED"
    assert final["total_price"] == order["total_price"]
    with Session(db) as session:
        assert [session.get(Product, pid).stock_quantity for pid in (pid_a, pid_b)] == [3, 5]


def test_postgres_schema_constraints_and_cors(pg_shop):
    api, db = pg_shop
    buyer_id, seller_id = user(db, "buyer", 1), user(db, "seller", 1)
    pid = product(api, seller_id)
    assert add(api, buyer_id, pid, 1).status_code == 201
    assert place(api, buyer_id).status_code == 201
    for statement in (
        "UPDATE products SET stock_quantity = -1",
        "UPDATE order_items SET subtotal = subtotal + 1",
        "UPDATE order_fulfillments SET status = 'CANCELLED'",
        "UPDATE orders SET payment_status = 'PAID'",
        "DELETE FROM products",
    ):
        with pytest.raises(IntegrityError), db.begin() as conn:
            conn.exec_driver_sql(statement)

    response = api.options("/buyer/orders", headers={
        "Origin": "http://localhost:5173",
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "Authorization, Content-Type, Idempotency-Key, Idempotency-Replay-Only",
    })
    assert response.status_code == 200


def wait_for_blocked(db, blocker, minimum=1):
    deadline = monotonic() + 5
    with db.connect().execution_options(isolation_level="AUTOCOMMIT") as observer:
        while monotonic() < deadline:
            blocked = observer.scalars(text("""
                SELECT pid FROM pg_stat_activity
                WHERE application_name = current_setting('application_name')
                AND :blocker = ANY(pg_blocking_pids(pid))
            """), {"blocker": blocker}).all()
            if len(blocked) >= minimum:
                return blocked
            sleep(0.025)
    pytest.fail("Expected PostgreSQL to block a competing transaction")


@pytest.mark.parametrize("same_buyer", [True, False])
def test_postgres_concurrent_checkouts(pg_shop, same_buyer):
    api, db = pg_shop
    seller_id, first_buyer = user(db, "seller", 1), user(db, "buyer", 1)
    second_buyer = first_buyer if same_buyer else user(db, "buyer", 2)
    pid = product(api, seller_id, stock=2)
    for buyer_id in {first_buyer, second_buyer}:
        assert add(api, buyer_id, pid, 2).status_code == 201

    with ThreadPoolExecutor(2) as pool:
        with db.begin() as blocker:
            table, row_id = ("users", first_buyer) if same_buyer else ("products", pid)
            blocker.execute(text(f"SELECT id FROM {table} WHERE id = :id FOR NO KEY UPDATE"), {"id": row_id})
            blocker_pid = blocker.scalar(text("SELECT pg_backend_pid()"))
            first = pool.submit(place, api, first_buyer)
            first_waiter, = wait_for_blocked(db, blocker_pid)
            second = pool.submit(place, api, second_buyer)
            wait_for_blocked(db, first_waiter)
        responses = [first.result(timeout=10), second.result(timeout=10)]

    assert [response.status_code for response in responses] == ([201, 201] if same_buyer else [201, 409])
    if same_buyer:
        assert responses[0].json()["id"] == responses[1].json()["id"]
    with Session(db) as session:
        assert count(session, Order) == 1
        assert count(session, CartItem) == (0 if same_buyer else 1)
        assert session.get(Product, pid).stock_quantity == 0


def test_postgres_cart_mutation_waits_for_checkout(pg_shop):
    api, db = pg_shop
    buyer_id, seller_id = user(db, "buyer", 1), user(db, "seller", 1)
    purchased, newly_added = product(api, seller_id), product(api, seller_id, name="Dried Mango")
    assert add(api, buyer_id, purchased, 1).status_code == 201
    with ThreadPoolExecutor(2) as pool:
        with db.begin() as blocker:
            blocker.execute(text("SELECT id FROM products WHERE id = :id FOR NO KEY UPDATE"), {"id": purchased})
            checkout = pool.submit(place, api, buyer_id)
            checkout_pid, = wait_for_blocked(db, blocker.scalar(text("SELECT pg_backend_pid()")))
            mutation = pool.submit(add, api, buyer_id, newly_added, 1)
            wait_for_blocked(db, checkout_pid)
        assert checkout.result(timeout=10).status_code == 201
        assert mutation.result(timeout=10).status_code == 201

    cart = api.get("/buyer/cart", headers=headers(buyer_id)).json()
    assert [item["product_id"] for item in cart["items"]] == [newly_added]


def test_postgres_concurrent_cancellation_restores_once(pg_shop):
    api, db = pg_shop
    buyer_id, seller_id = user(db, "buyer", 1), user(db, "seller", 1)
    pid = product(api, seller_id, stock=6)
    assert add(api, buyer_id, pid, 2).status_code == 201
    fulfillment_id = place(api, buyer_id).json()["fulfillments"][0]["id"]
    with ThreadPoolExecutor(2) as pool:
        with db.begin() as blocker:
            blocker.execute(
                text("SELECT id FROM order_fulfillments WHERE id = :id FOR UPDATE"), {"id": fulfillment_id},
            )
            first = pool.submit(change, api, seller_id, fulfillment_id, "CANCELLED")
            first_waiter, = wait_for_blocked(db, blocker.scalar(text("SELECT pg_backend_pid()")))
            second = pool.submit(change, api, seller_id, fulfillment_id, "CANCELLED")
            wait_for_blocked(db, first_waiter)
        assert first.result(timeout=10).status_code == 200
        assert second.result(timeout=10).status_code == 409
    with Session(db) as session:
        assert session.get(Product, pid).stock_quantity == 6


def test_postgres_cancellation_rollback_keeps_stock_and_status(pg_shop):
    api, db = pg_shop
    buyer_id, seller_id = user(db, "buyer", 1), user(db, "seller", 1)
    first = product(api, seller_id, stock=3)
    second = product(api, seller_id, stock=3)
    for pid in (first, second):
        assert add(api, buyer_id, pid, 1).status_code == 201
    fulfillment_id = place(api, buyer_id).json()["fulfillments"][0]["id"]

    with Session(db) as session, session.begin():
        session.get(Product, second).stock_quantity = 2_147_483_647
    assert change(api, seller_id, fulfillment_id, "CANCELLED").status_code == 409
    with Session(db) as session:
        assert session.get(Product, first).stock_quantity == 2
        fulfillment = session.get(OrderFulfillment, fulfillment_id)
        assert fulfillment.status == "PENDING"
        assert fulfillment.cancelled_at is None


def test_order_pagination_is_deterministic(shop):
    api, db = shop
    buyer_id, seller_id = user(db, "buyer", 1), user(db, "seller", 1)
    pid = product(api, seller_id)
    order_ids = []
    for key in ("first", "second", "third"):
        assert add(api, buyer_id, pid, 1).status_code == 201
        response = place(api, buyer_id, key)
        assert response.status_code == 201
        order_ids.append(response.json()["id"])

    with Session(db) as session, session.begin():
        session.execute(text("UPDATE orders SET created_at = '2026-12-09 08:00:00'"))
    first = api.get("/buyer/orders?page_size=2", headers=headers(buyer_id)).json()
    second = api.get("/buyer/orders?page_size=2&page=2", headers=headers(buyer_id)).json()
    assert first["total"] == second["total"] == 3
    assert [entry["id"] for entry in first["items"] + second["items"]] == order_ids[::-1]
