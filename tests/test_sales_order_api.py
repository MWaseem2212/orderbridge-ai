from datetime import date
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend.api.dependencies import get_current_user
from backend.api.v1.endpoints import sales_orders as sales_orders_endpoint
from backend.core.database import SessionLocal, get_db
from backend.core.security import hash_password
from backend.main import app
from backend.models.document import OrderDocument
from backend.models.order import Order
from backend.models.user import User
from backend.services.erpnext_client import ERPNextAPIError


@pytest.fixture
def sales_order_api_context():
    db = SessionLocal()

    user = User(
        email=f"sales-api-{uuid4().hex}@example.com",
        full_name="Sales Order API Test User",
        hashed_password=hash_password("TestPassword123!"),
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    order = Order(
        customer_name="Hamza Footwear",
        customer_po_number="HF-PO-1001",
        po_date=date(2026, 12, 20),
        delivery_date=date(2026, 12, 21),
        currency="PKR",
        total_amount=45000,
        status="draft",
        created_by_id=user.id,
    )
    db.add(order)
    db.commit()
    db.refresh(order)

    document = OrderDocument(
        order_id=order.id,
        uploaded_by_id=user.id,
        original_filename="purchase_order.pdf",
        storage_key=f"sales-api-{uuid4().hex}",
        sha256="a" * 64,
        file_size_bytes=100,
        extraction_status="extracted",
        extracted_data={
            "customer_name": "Hamza Footwear",
            "customer_po_number": "HF-PO-1001",
            "po_date": "2026-12-20",
            "currency": "PKR",
            "total_amount": "45000.00",
            "line_items": [
                {
                    "product_name": "Sports Shoes",
                    "quantity": "10",
                    "unit_price": "4500",
                    "line_total": "45000",
                }
            ],
            "confidence": 0.95,
            "warnings": [],
        },
        matching_status="completed",
        matching_results={
            "customer": {
                "status": "matched",
                "matched_customer": {"name": "CUST-0001"},
            },
            "line_items": [
                {
                    "status": "matched",
                    "matched_item": {
                        "name": "ITEM-0001",
                        "stock_uom": "Nos",
                    },
                    "selling_prices": [
                        {
                            "price_list": "Standard Selling",
                            "price_list_rate": 4500,
                            "currency": "PKR",
                        }
                    ],
                    "warehouse_stock": [],
                }
            ],
        },
        validation_status="passed",
        validation_results={"status": "passed"},
    )
    db.add(document)
    db.commit()
    db.refresh(document)

    def override_db():
        yield db

    def override_user():
        return user

    previous_db_override = app.dependency_overrides.get(get_db)
    previous_user_override = app.dependency_overrides.get(
        get_current_user
    )

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user] = override_user

    client = TestClient(app)

    yield {
        "client": client,
        "db": db,
        "user": user,
        "order": order,
        "document": document,
    }

    if previous_db_override is None:
        app.dependency_overrides.pop(get_db, None)
    else:
        app.dependency_overrides[get_db] = previous_db_override

    if previous_user_override is None:
        app.dependency_overrides.pop(get_current_user, None)
    else:
        app.dependency_overrides[get_current_user] = (
            previous_user_override
        )

    db.query(OrderDocument).filter(
        OrderDocument.order_id == order.id
    ).delete(synchronize_session=False)

    db.query(Order).filter(
        Order.id == order.id
    ).delete(synchronize_session=False)

    db.query(User).filter(
        User.id == user.id
    ).delete(synchronize_session=False)

    db.commit()
    db.close()


def sales_order_url(context):
    return (
        f"/api/v1/orders/{context['order'].id}"
        f"/documents/{context['document'].id}/sales-order"
    )


class SuccessfulERPNextClient:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def create_document(self, doctype, document_data):
        assert doctype == "Sales Order"
        assert document_data["docstatus"] == 0
        return {"name": "SAL-ORD-TEST-0001"}


class FailingERPNextClient:
    def __init__(self, status_code):
        self.status_code = status_code

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def create_document(self, doctype, document_data):
        raise ERPNextAPIError(
            "Simulated ERPNext failure.",
            self.status_code,
        )


def test_sales_order_endpoint_creates_and_persists_order(
    sales_order_api_context,
    monkeypatch,
):
    context = sales_order_api_context

    monkeypatch.setattr(
        sales_orders_endpoint,
        "ERPNextClient",
        SuccessfulERPNextClient,
    )

    response = context["client"].post(
        sales_order_url(context),
        json={"approved": True},
    )

    assert response.status_code == 200

    data = response.json()
    assert data["order_id"] == context["order"].id
    assert data["erpnext_sales_order_id"] == "SAL-ORD-TEST-0001"
    assert data["sales_order_creation_status"] == "created"
    assert data["sales_order_approved_at"] is not None
    assert data["sales_order_created_at"] is not None
    assert data["sales_order_error"] is None

    context["db"].refresh(context["order"])
    assert context["order"].sales_order_creation_status == "created"
    assert context["order"].erpnext_sales_order_id == (
        "SAL-ORD-TEST-0001"
    )


def test_sales_order_endpoint_requires_explicit_approval(
    sales_order_api_context,
):
    context = sales_order_api_context

    response = context["client"].post(
        sales_order_url(context),
        json={"approved": False},
    )

    assert response.status_code == 422
    assert context["order"].sales_order_creation_status == "pending"


def test_sales_order_endpoint_rejects_missing_approval(
    sales_order_api_context,
):
    context = sales_order_api_context

    response = context["client"].post(
        sales_order_url(context),
        json={},
    )

    assert response.status_code == 422


def test_sales_order_endpoint_rejects_unvalidated_document(
    sales_order_api_context,
):
    context = sales_order_api_context
    context["document"].validation_status = "review_required"
    context["db"].commit()

    response = context["client"].post(
        sales_order_url(context),
        json={"approved": True},
    )

    assert response.status_code == 409
    assert context["order"].sales_order_creation_status == "pending"


def test_sales_order_endpoint_rejects_already_created_order(
    sales_order_api_context,
):
    context = sales_order_api_context
    context["order"].erpnext_sales_order_id = "SAL-EXISTING-001"
    context["order"].sales_order_creation_status = "created"
    context["db"].commit()

    response = context["client"].post(
        sales_order_url(context),
        json={"approved": True},
    )

    assert response.status_code == 409


@pytest.mark.parametrize("state", ["creating", "unknown"])
def test_sales_order_endpoint_blocks_unsafe_retry(
    sales_order_api_context,
    state,
):
    context = sales_order_api_context
    context["order"].sales_order_creation_status = state
    context["db"].commit()

    response = context["client"].post(
        sales_order_url(context),
        json={"approved": True},
    )

    assert response.status_code == 409
    assert context["order"].sales_order_creation_status == state


def test_sales_order_endpoint_hides_another_users_order(
    sales_order_api_context,
):
    context = sales_order_api_context
    db = context["db"]

    another_user = User(
        email=f"sales-other-{uuid4().hex}@example.com",
        full_name="Another User",
        hashed_password=hash_password("TestPassword123!"),
        is_active=True,
    )
    db.add(another_user)
    db.commit()
    db.refresh(another_user)

    other_order = Order(
        customer_name="Other Customer",
        created_by_id=another_user.id,
    )
    db.add(other_order)
    db.commit()
    db.refresh(other_order)

    other_document = OrderDocument(
        order_id=other_order.id,
        uploaded_by_id=another_user.id,
        original_filename="other.pdf",
        storage_key=f"other-{uuid4().hex}",
        sha256="b" * 64,
        file_size_bytes=100,
        extraction_status="extracted",
        extracted_data={},
        matching_status="not_started",
        validation_status="not_started",
    )
    db.add(other_document)
    db.commit()
    db.refresh(other_document)

    response = context["client"].post(
        (
            f"/api/v1/orders/{other_order.id}"
            f"/documents/{other_document.id}/sales-order"
        ),
        json={"approved": True},
    )

    assert response.status_code == 404

    db.delete(other_document)
    db.delete(other_order)
    db.delete(another_user)
    db.commit()


@pytest.mark.parametrize(
    ("erp_status", "expected_state"),
    [
        (403, "failed"),
        (500, "unknown"),
        (408, "unknown"),
    ],
)
def test_sales_order_endpoint_persists_erpnext_failure_state(
    sales_order_api_context,
    monkeypatch,
    erp_status,
    expected_state,
):
    context = sales_order_api_context

    monkeypatch.setattr(
        sales_orders_endpoint,
        "ERPNextClient",
        lambda: FailingERPNextClient(erp_status),
    )

    response = context["client"].post(
        sales_order_url(context),
        json={"approved": True},
    )

    assert response.status_code == 502

    context["db"].refresh(context["order"])

    assert (
        context["order"].sales_order_creation_status
        == expected_state
    )
    assert context["order"].sales_order_error


def test_sales_order_endpoint_rejects_missing_authentication(
    sales_order_api_context,
):
    context = sales_order_api_context

    app.dependency_overrides.pop(get_current_user, None)

    try:
        response = context["client"].post(
            sales_order_url(context),
            json={"approved": True},
        )
    finally:
        app.dependency_overrides[get_current_user] = (
            lambda: context["user"]
        )

    assert response.status_code == 401
