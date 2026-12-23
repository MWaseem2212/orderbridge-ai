from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend.core.database import SessionLocal, get_db
from backend.core.security import create_access_token, hash_password
from backend.main import app
from backend.models.order import Order
from backend.models.user import User


@pytest.fixture
def admin_dashboard_context():
    db = SessionLocal()

    admin = User(
        email=f"dashboard-admin-{uuid4().hex}@example.com",
        full_name="Dashboard Admin",
        hashed_password=hash_password("TestPassword123!"),
        role="admin",
        is_active=True,
    )
    operator = User(
        email=f"dashboard-operator-{uuid4().hex}@example.com",
        full_name="Dashboard Operator",
        hashed_password=hash_password("TestPassword123!"),
        role="operator",
        is_active=True,
    )

    db.add_all([admin, operator])
    db.commit()
    db.refresh(admin)
    db.refresh(operator)

    rejected = Order(
        created_by_id=operator.id,
        status="rejected",
        currency="PKR",
    )
    approved = Order(
        created_by_id=operator.id,
        status="draft",
        currency="PKR",
        sales_order_creation_status="created",
        erpnext_sales_order_id=f"SAL-TEST-{uuid4().hex[:10]}",
    )

    db.add_all([rejected, approved])
    db.commit()
    db.refresh(rejected)
    db.refresh(approved)

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db

    client = TestClient(app)
    admin_headers = {
        "Authorization": f"Bearer {create_access_token(str(admin.id))}"
    }
    operator_headers = {
        "Authorization": f"Bearer {create_access_token(str(operator.id))}"
    }

    yield {
        "client": client,
        "db": db,
        "admin": admin,
        "operator": operator,
        "admin_headers": admin_headers,
        "operator_headers": operator_headers,
        "order_ids": {rejected.id, approved.id},
        "operator_id": operator.id,
    }

    app.dependency_overrides.clear()

    db.query(Order).filter(
        Order.created_by_id.in_([admin.id, operator.id])
    ).delete(synchronize_session=False)

    db.delete(admin)
    db.delete(operator)
    db.commit()
    db.close()


def test_admin_dashboard_returns_all_operators_orders_and_activity(
    admin_dashboard_context,
):
    response = admin_dashboard_context["client"].get(
        "/api/v1/admin/orders",
        headers=admin_dashboard_context["admin_headers"],
    )

    assert response.status_code == 200

    data = response.json()
    order_ids = {order["id"] for order in data["orders"]}

    # Admin dashboard must include both orders created by this test.
    assert admin_dashboard_context["order_ids"].issubset(order_ids)

    # Global totals may include existing production-like test database data.
    assert data["totals"]["total"] >= 2
    assert data["totals"]["approved"] >= 1
    assert data["totals"]["rejected"] >= 1

    # Other real operators may also appear. Verify this test's operator only.
    dashboard_operator = next(
        (
            item
            for item in data["operators"]
            if item["id"] == admin_dashboard_context["operator_id"]
        ),
        None,
    )

    assert dashboard_operator is not None
    assert dashboard_operator["total"] == 2
    assert dashboard_operator["approved"] == 1
    assert dashboard_operator["rejected"] == 1


def test_non_admin_cannot_access_admin_dashboard(admin_dashboard_context):
    response = admin_dashboard_context["client"].get(
        "/api/v1/admin/orders",
        headers=admin_dashboard_context["operator_headers"],
    )

    assert response.status_code == 403
