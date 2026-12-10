"""Seller product API tests and opt-in PostgreSQL stock boundary verification."""

import os
from decimal import Decimal

os.environ.setdefault("JWT_SECRET_KEY", "isolated-test-secret-at-least-32-characters")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core import dependencies
from app.core.security import create_access_token
from app.main import app
from app.models.cart_item import CartItem
from app.models.product import Product
from app.models.user import Base, User
from app.routers import seller
from tests.final_postgres import isolated_engine


PRODUCT_BODY = {
    "name": "Dried mango",
    "description": "Unsweetened dried mango",
    "category": "Fruit",
    "price": "12.50",
    "pack_size": "250 g",
    "stock_quantity": 5,
    "image_url": "https://example.com/mango.jpg",
    "origin": "Sri Lanka",
    "ingredients": "Mango",
    "allergens": "None declared",
    "packaging": "Resealable pouch",
    "shelf_life": "12 months",
    "storage_instructions": "Store in a cool, dry place",
}


@pytest.fixture
def client(monkeypatch):
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    monkeypatch.setattr(dependencies, "engine", engine)
    monkeypatch.setattr(seller, "engine", engine)
    with TestClient(app) as api:
        yield api, engine
    engine.dispose()


def add_user(engine, role, number=1):
    with Session(engine) as session:
        user = User(
            name=f"{role} {number}",
            email=f"{role}{number}@example.com",
            hashed_password="unused",
            role=role,
        )
        session.add(user)
        session.commit()
        return user.id


def auth_header(user_id):
    return {"Authorization": f"Bearer {create_access_token(user_id)}"}


def test_seller_creates_saved_product_with_own_id(client):
    api, engine = client
    seller_id = add_user(engine, "seller")
    add_user(engine, "seller", number=2)

    response = api.post("/seller/products", json=PRODUCT_BODY, headers=auth_header(seller_id))

    assert response.status_code == 201
    body = response.json()
    assert body["id"] > 0
    assert body["seller_id"] == seller_id
    assert body["price"] == "12.50"
    assert body["is_active"] is True
    for field, value in PRODUCT_BODY.items():
        assert body[field] == value
    with Session(engine) as session:
        saved = session.scalar(select(Product))
        assert saved.id == body["id"]
        assert saved.seller_id == seller_id
        assert saved.price == Decimal("12.50")
        assert saved.stock_quantity == 5
        assert saved.is_active is True


@pytest.mark.parametrize(("stock", "status"), [
    (0, 201), (5, 201), (2_147_483_647, 201), (2_147_483_648, 422), (-1, 422), (1.5, 422),
])
def test_postgres_stock_quantity_boundary(monkeypatch, stock, status):
    if os.getenv("DRYLEAF_FINAL_PG_TESTS") != "1":
        pytest.skip("Use the Final Integration PostgreSQL test runner")
    with isolated_engine() as engine:
        monkeypatch.setattr(dependencies, "engine", engine)
        monkeypatch.setattr(seller, "engine", engine)
        seller_id = add_user(engine, "seller")
        with TestClient(app) as api:
            response = api.post("/seller/products", json={**PRODUCT_BODY, "stock_quantity": stock},
                                headers=auth_header(seller_id))
        assert response.status_code == status
        with Session(engine) as session:
            if status == 201:
                assert response.json()["stock_quantity"] == stock
                assert session.scalars(select(Product.stock_quantity)).all() == [stock]
            else:
                assert response.json()["detail"][0]["loc"] == ["body", "stock_quantity"]
                assert session.scalars(select(Product.id)).all() == []


def test_buyer_cannot_create_product(client):
    api, engine = client
    buyer_id = add_user(engine, "buyer")
    response = api.post("/seller/products", json=PRODUCT_BODY, headers=auth_header(buyer_id))
    assert response.status_code == 403
    with Session(engine) as session:
        assert session.scalar(select(Product)) is None


def test_unauthenticated_cannot_create_product(client):
    api, engine = client
    assert api.post("/seller/products", json=PRODUCT_BODY).status_code == 401
    with Session(engine) as session:
        assert session.scalar(select(Product)) is None


@pytest.mark.parametrize("changes", [
    {"name": "   "},
    {"category": ""},
    {"price": "0"},
    {"price": "-2.00"},
    {"price": "1.234"},
    {"price": "12345678901.00"},
    {"stock_quantity": -1},
    {"image_url": "not-a-url"},
    {"image_url": "https://example.com/" + "a" * 2048},
    {"seller_id": 999},
    {"is_active": False},
    {"origin": "   "},
])
def test_invalid_product_fields_are_rejected(client, changes):
    api, engine = client
    seller_id = add_user(engine, "seller")
    response = api.post(
        "/seller/products", json={**PRODUCT_BODY, **changes}, headers=auth_header(seller_id)
    )
    assert response.status_code == 422
    with Session(engine) as session:
        assert session.scalar(select(Product)) is None


def create_for(api, seller_id, **fields):
    response = api.post(
        "/seller/products", json={**PRODUCT_BODY, **fields}, headers=auth_header(seller_id)
    )
    assert response.status_code == 201
    return response.json()


def test_seller_product_list_includes_own_active_and_inactive_products(client):
    api, engine = client
    seller_id = add_user(engine, "seller")
    other_id = add_user(engine, "seller", number=2)
    headers = auth_header(seller_id)
    assert api.get("/seller/products", headers=headers).json() == {"items": [], "total": 0}
    first = create_for(api, seller_id)
    second = create_for(api, seller_id, name="Dried pineapple")
    create_for(api, other_id)
    response = api.patch(
        f"/seller/products/{first['id']}/availability", json={"is_active": False}, headers=headers
    )
    assert response.status_code == 200
    listing = api.get("/seller/products", headers=headers)
    assert listing.status_code == 200
    assert listing.json() == {"items": [second, {**first, "is_active": False}], "total": 2}


def test_product_patch_updates_only_supplied_fields(client):
    api, engine = client
    seller_id = add_user(engine, "seller")
    product = create_for(api, seller_id)
    changes = {"price": "13.75", "origin": "  Matale  ", "image_url": None, "allergens": None}
    response = api.patch(
        f"/seller/products/{product['id']}", json=changes, headers=auth_header(seller_id)
    )
    assert response.status_code == 200
    expected = {**product, **changes, "origin": "Matale"}
    assert response.json() == expected
    assert api.get("/seller/products", headers=auth_header(seller_id)).json()["items"] == [expected]


@pytest.mark.parametrize("changes", [
    {}, {"origin": " "}, {"origin": None}, {"name": None},
    {"price": "12.345"}, {"price": "0"}, {"price": None},
    {"stock_quantity": 10}, {"seller_id": 999}, {"id": 999},
    {"is_active": False}, {"unknown": "value"},
    {"name": "Do not save", "image_url": "not-a-url"},
])
def test_invalid_patch_does_not_change_product(client, changes):
    api, engine = client
    seller_id = add_user(engine, "seller")
    product = create_for(api, seller_id)
    headers = auth_header(seller_id)
    assert api.patch(f"/seller/products/{product['id']}", json=changes, headers=headers).status_code == 422
    assert api.get("/seller/products", headers=headers).json()["items"] == [product]


def test_availability_is_repeatable_and_preserves_cart_reference(client):
    api, engine = client
    seller_id = add_user(engine, "seller")
    buyer_id = add_user(engine, "buyer")
    product = create_for(api, seller_id)
    with Session(engine) as session, session.begin():
        session.add(CartItem(buyer_id=buyer_id, product_id=product["id"], quantity=2))

    path = f"/seller/products/{product['id']}/availability"
    for active in (False, False, True):
        response = api.patch(path, json={"is_active": active}, headers=auth_header(seller_id))
        assert response.status_code == 200
        assert response.json() == {**product, "is_active": active}
    with Session(engine) as session:
        item = session.scalar(select(CartItem))
        assert (item.buyer_id, item.product_id, item.quantity) == (buyer_id, product["id"], 2)


@pytest.mark.parametrize("payload", [
    {}, {"is_active": "false"}, {"is_active": 0}, {"is_active": None},
    {"is_active": False, "stock_quantity": 0},
])
def test_availability_rejects_invalid_payload(client, payload):
    api, engine = client
    seller_id = add_user(engine, "seller")
    product = create_for(api, seller_id)
    headers = auth_header(seller_id)
    response = api.patch(f"/seller/products/{product['id']}/availability", json=payload, headers=headers)
    assert response.status_code == 422
    assert api.get("/seller/products", headers=headers).json()["items"] == [product]


def test_management_requires_seller_authentication(client):
    api, engine = client
    buyer = auth_header(add_user(engine, "buyer"))
    requests = [
        ("/seller/products", api.get, {}),
        ("/seller/products/1", api.patch, {"json": {"name": "Updated"}}),
        ("/seller/products/1/availability", api.patch, {"json": {"is_active": False}}),
    ]
    for path, send, options in requests:
        assert send(path, **options).status_code == 401
        assert send(path, headers={"Authorization": "Bearer invalid"}, **options).status_code == 401
        assert send(path, headers=buyer, **options).status_code == 403


@pytest.mark.parametrize(("suffix", "payload"), [
    ("", {"name": "Not allowed"}),
    ("/availability", {"is_active": False}),
])
def test_patch_does_not_distinguish_missing_and_non_owned_products(client, suffix, payload):
    api, engine = client
    seller_id = add_user(engine, "seller")
    other_id = add_user(engine, "seller", number=2)
    product = create_for(api, other_id)
    for product_id in (product["id"], product["id"] + 999):
        response = api.patch(
            f"/seller/products/{product_id}{suffix}", json=payload, headers=auth_header(seller_id)
        )
        assert response.status_code == 404
        assert response.json() == {"detail": "Product not found"}
    assert api.get("/seller/products", headers=auth_header(other_id)).json()["items"] == [product]
