import pytest
from fastapi.testclient import TestClient

from tests.live_api import sqlite_api


def test_all_live_fixture_routes_use_sqlite():
    def account(client, role):
        login = {"email": f"{role}@example.com", "password": "IsolatedTestPassword!"}
        assert client.post("/auth/register", json={**login, "name": role, "role": role}).status_code == 201
        token = client.post("/auth/login", json=login).json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    with sqlite_api() as (app, postgres), TestClient(app) as client:
        with pytest.raises(RuntimeError, match="cannot access the application PostgreSQL engine"):
            postgres.connect()
        assert client.get("/db-check").json() == {"status": "connected", "database": "dryleaf_sqlite_fixture"}
        seller, buyer = (account(client, role) for role in ("seller", "buyer"))
        product = client.post("/seller/products", headers=seller, json={
            "name": "Dried apple", "description": "Integration fixture", "category": "Fruit",
            "price": "12.50", "pack_size": "100 g", "stock_quantity": 3, "origin": "Matara",
        })
        assert product.status_code == 201
        product_id = product.json()["id"]
        assert client.get(f"/products/{product_id}", headers=buyer).status_code == 200
        assert client.post("/buyer/cart/items", headers=buyer, json={"product_id": product_id, "quantity": 2}).status_code == 201
        order = client.post("/buyer/orders", headers={**buyer, "Idempotency-Key": "sqlite-fixture"}, json={
            "payment_method": "TEST_PAYMENT", "delivery": {
                "recipient_name": "Test Buyer", "phone": "0775551234", "address_line_1": "Fixture address",
                "city": "Matara", "postal_code": "81000", "country": "Sri Lanka",
            },
        })
        assert order.status_code == 201
        assert order.json()["total_price"] == "25.00"
        assert client.get("/buyer/cart", headers=buyer).json()["items"] == []
        order_id = order.json()["id"]
        fulfillment_id = order.json()["fulfillments"][0]["id"]
        assert client.get(f"/buyer/orders/{order_id}", headers=buyer).json()["id"] == order_id
        assert client.get(f"/seller/orders/{fulfillment_id}", headers=seller).json()["id"] == fulfillment_id
