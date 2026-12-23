from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.api.dependencies import get_current_user
from backend.core.database import SessionLocal, get_db
from backend.core.security import create_access_token, hash_password
from backend.main import app
from backend.models.order import Order
from backend.models.user import User


@pytest.fixture
def order_test_context():
    db = SessionLocal()

    user = User(
        email=f"orders-{uuid4().hex}@example.com",
        full_name="Orders Test User",
        hashed_password=hash_password("TestPassword123!"),
        is_active=True,
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db

    token = create_access_token(str(user.id))

    client = TestClient(app)

    yield {
        "client": client,
        "db": db,
        "user": user,
        "headers": {"Authorization": f"Bearer {token}"},
    }

    app.dependency_overrides.clear()

    db.query(Order).filter(
        Order.created_by_id == user.id
    ).delete(synchronize_session=False)

    db.delete(user)
    db.commit()
    db.close()


def test_authenticated_user_can_create_order(order_test_context):
    client = order_test_context["client"]
    headers = order_test_context["headers"]

    response = client.post(
        "/api/v1/orders/",
        headers=headers,
        json={
            "customer_name": "Hamza Footwear",
            "customer_po_number": "HF-PO-1001",
            "po_date": "2026-12-20",
            "currency": "PKR",
            "total_amount": "45000.00",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["customer_name"] == "Hamza Footwear"
    assert data["customer_po_number"] == "HF-PO-1001"
    assert data["currency"] == "PKR"
    assert data["status"] == "draft"
    assert data["created_by_id"] == order_test_context["user"].id


def test_user_can_list_own_orders(order_test_context):
    client = order_test_context["client"]
    headers = order_test_context["headers"]

    client.post(
        "/api/v1/orders/",
        headers=headers,
        json={"customer_name": "Hamza Footwear"},
    )

    response = client.get(
        "/api/v1/orders/",
        headers=headers,
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["customer_name"] == "Hamza Footwear"


def test_user_can_view_order_detail(order_test_context):
    client = order_test_context["client"]
    headers = order_test_context["headers"]

    create_response = client.post(
        "/api/v1/orders/",
        headers=headers,
        json={"customer_name": "Hamza Footwear"},
    )

    order_id = create_response.json()["id"]

    response = client.get(
        f"/api/v1/orders/{order_id}",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["id"] == order_id


def test_user_can_cancel_draft_order(order_test_context):
    client = order_test_context["client"]
    headers = order_test_context["headers"]

    create_response = client.post(
        "/api/v1/orders/",
        headers=headers,
        json={"customer_name": "Hamza Footwear"},
    )

    order_id = create_response.json()["id"]

    response = client.patch(
        f"/api/v1/orders/{order_id}/status",
        headers=headers,
        json={"status": "cancelled"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"


def test_cancelled_order_cannot_be_changed_again(order_test_context):
    client = order_test_context["client"]
    headers = order_test_context["headers"]

    create_response = client.post(
        "/api/v1/orders/",
        headers=headers,
        json={"customer_name": "Hamza Footwear"},
    )

    order_id = create_response.json()["id"]

    client.patch(
        f"/api/v1/orders/{order_id}/status",
        headers=headers,
        json={"status": "cancelled"},
    )

    response = client.patch(
        f"/api/v1/orders/{order_id}/status",
        headers=headers,
        json={"status": "cancelled"},
    )

    assert response.status_code == 409


def test_orders_require_authentication(order_test_context):
    client = order_test_context["client"]

    response = client.get("/api/v1/orders/")

    assert response.status_code == 401


def test_user_cannot_access_another_users_order(order_test_context):
    client = order_test_context["client"]
    db = order_test_context["db"]
    headers = order_test_context["headers"]

    create_response = client.post(
        "/api/v1/orders/",
        headers=headers,
        json={"customer_name": "Hamza Footwear"},
    )

    order_id = create_response.json()["id"]

    another_user = User(
        email=f"another-{uuid4().hex}@example.com",
        full_name="Another Test User",
        hashed_password=hash_password("TestPassword123!"),
        is_active=True,
    )

    db.add(another_user)
    db.commit()
    db.refresh(another_user)

    another_token = create_access_token(str(another_user.id))

    another_headers = {
        "Authorization": f"Bearer {another_token}"
    }

    response = client.get(
        f"/api/v1/orders/{order_id}",
        headers=another_headers,
    )

    assert response.status_code == 404

    db.delete(another_user)
    db.commit()


def test_invalid_customer_name_is_rejected(order_test_context):
    client = order_test_context["client"]
    headers = order_test_context["headers"]

    response = client.post(
        "/api/v1/orders/",
        headers=headers,
        json={"customer_name": " "},
    )

    assert response.status_code == 422


def test_authenticated_user_can_create_order_before_pdf_extraction(
    order_test_context,
):
    response = order_test_context["client"].post(
        "/api/v1/orders/",
        headers=order_test_context["headers"],
        json={},
    )

    assert response.status_code == 201
    assert response.json()["customer_name"] is None
    assert response.json()["status"] == "draft"
