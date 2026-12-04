from decimal import Decimal

from fastapi.testclient import TestClient

from app.config import settings

OPERATOR_HEADERS = {"X-Operator-Key": settings.operator_api_key}


def test_successful_order_deducts_stock_and_snapshots_items(client: TestClient):
    menu = client.get("/api/v1/menu").json()
    sandwich = next(item for item in menu if item["name"] == "Veg Sandwich")
    coffee = next(item for item in menu if item["name"] == "Cold Coffee")

    response = client.post(
        "/api/v1/orders",
        json={
            "customer_name": "Aarav",
            "items": [
                {"menu_item_id": sandwich["id"], "quantity": 2},
                {"menu_item_id": coffee["id"], "quantity": 1},
            ],
        },
    )

    assert response.status_code == 201
    order = response.json()
    assert order["order_number"].startswith("CB-")
    assert order["status"] == "Pending"
    assert order["payment_status"] == "paid_at_counter"
    assert Decimal(order["total_amount"]) == Decimal("140.00")
    assert len(order["items"]) == 2

    # Verify snapshots and tracking endpoint
    tracked = client.get(f"/api/v1/orders/{order['order_number']}")
    assert tracked.status_code == 200
    assert tracked.json()["items"][0]["item_name_snapshot"] in {"Veg Sandwich", "Cold Coffee"}

    # Verify stock deducted accurately
    updated_menu = client.get("/api/v1/menu").json()
    updated_sandwich = next(i for i in updated_menu if i["id"] == sandwich["id"])
    updated_coffee = next(i for i in updated_menu if i["id"] == coffee["id"])
    assert updated_sandwich["stock_quantity"] == 8
    assert updated_coffee["stock_quantity"] == 1


def test_insufficient_stock_rolls_back_entire_order(client: TestClient):
    menu = client.get("/api/v1/menu").json()
    sandwich = next(item for item in menu if item["name"] == "Veg Sandwich")
    coffee = next(item for item in menu if item["name"] == "Cold Coffee")

    # Sandwich has 10 (requesting 3), Cold Coffee has 2 (requesting 5 -> should fail & roll back).
    response = client.post(
        "/api/v1/orders",
        json={
            "customer_name": "Priya",
            "items": [
                {"menu_item_id": sandwich["id"], "quantity": 3},
                {"menu_item_id": coffee["id"], "quantity": 5},
            ],
        },
    )

    assert response.status_code == 409
    body = response.json()
    assert body["error"]["code"] == "INSUFFICIENT_STOCK"
    assert "Cold Coffee" in body["error"]["message"]

    # Confirm sandwich stock was NOT deducted and no order was created.
    updated_menu = client.get("/api/v1/menu").json()
    updated_sandwich = next(i for i in updated_menu if i["id"] == sandwich["id"])
    updated_coffee = next(i for i in updated_menu if i["id"] == coffee["id"])
    assert updated_sandwich["stock_quantity"] == 10
    assert updated_coffee["stock_quantity"] == 2

    orders = client.get("/api/v1/operator/orders", headers=OPERATOR_HEADERS).json()
    assert orders == []


def test_invalid_order_status_transition_returns_409(client: TestClient):
    menu = client.get("/api/v1/menu").json()
    sandwich = next(item for item in menu if item["name"] == "Veg Sandwich")

    created = client.post(
        "/api/v1/orders",
        json={
            "customer_name": "Rohan",
            "items": [{"menu_item_id": sandwich["id"], "quantity": 1}],
        },
    ).json()
    order_id = created["id"]

    # Invalid jump: Pending -> Ready (must go Pending -> Preparing first)
    invalid_jump = client.patch(
        f"/api/v1/operator/orders/{order_id}/status",
        headers=OPERATOR_HEADERS,
        json={"status": "Ready"},
    )
    assert invalid_jump.status_code == 409
    assert invalid_jump.json()["error"]["code"] == "INVALID_STATUS_TRANSITION"

    # Valid sequence: Pending -> Preparing -> Ready -> Completed
    for next_status in ("Preparing", "Ready", "Completed"):
        res = client.patch(
            f"/api/v1/operator/orders/{order_id}/status",
            headers=OPERATOR_HEADERS,
            json={"status": next_status},
        )
        assert res.status_code == 200
        assert res.json()["status"] == next_status

    # Cannot transition out of Completed
    after_completed = client.patch(
        f"/api/v1/operator/orders/{order_id}/status",
        headers=OPERATOR_HEADERS,
        json={"status": "Preparing"},
    )
    assert after_completed.status_code == 409
    assert after_completed.json()["error"]["code"] == "INVALID_STATUS_TRANSITION"
