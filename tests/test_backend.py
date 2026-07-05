from fastapi.testclient import TestClient

from backend.main import app


client = TestClient(app)


def test_health_endpoint():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_menu_contains_inr_prices():
    response = client.get("/menu")
    data = response.json()

    assert response.status_code == 200
    assert data["currency"] == "INR"
    assert len(data["items"]) >= 8
    assert all("price" in item for item in data["items"])


def test_order_extracts_quantities_and_total():
    response = client.post(
        "/order",
        json={"text": "I want two classic burgers, one coke, and masala fries."},
    )
    data = response.json()

    assert response.status_code == 200
    assert data["intent"] == "create_order"
    assert data["subtotal"] == 456

    quantities = {item["name"]: item["quantity"] for item in data["items"]}
    assert quantities["classic burger"] == 2
    assert quantities["coke"] == 1
    assert quantities["masala fries"] == 1


def test_unknown_order_returns_warning():
    response = client.post("/order", json={"text": "Please play music for table five."})
    data = response.json()

    assert response.status_code == 200
    assert data["items"] == []
    assert data["warnings"]


def test_history_returns_saved_orders():
    client.post("/order", json={"text": "Add one veg sandwich."})
    response = client.get("/history", params={"limit": 5})
    data = response.json()

    assert response.status_code == 200
    assert data["items"]
    assert "order_id" in data["items"][0]

