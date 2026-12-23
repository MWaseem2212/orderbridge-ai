import uuid

import pytest

from fastapi.testclient import TestClient

from backend.api.dependencies import get_current_user
from backend.api.v1.endpoints import documents
from backend.core.config import settings
from backend.main import app
from backend.models.document import OrderDocument
from backend.models.order import Order
from backend.models.user import User
from backend.schemas.documents import PurchaseOrderExtraction


@pytest.fixture
def document_test_context(
    tmp_path,
    monkeypatch,
):
    from backend.core.database import SessionLocal

    db = SessionLocal()

    user = User(
        email=f"{uuid.uuid4().hex}@example.com",
        full_name="Document Test User",
        hashed_password="test-password-hash",
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    order = Order(
        customer_name="Test Customer",
        created_by_id=user.id,
    )

    db.add(order)
    db.commit()
    db.refresh(order)

    def override_current_user():
        return user

    app.dependency_overrides[get_current_user] = (
        override_current_user
    )

    monkeypatch.setattr(
        settings,
        "pdf_storage_dir",
        tmp_path,
    )

    client = TestClient(app)

    yield {
        "client": client,
        "user": user,
        "order": order,
        "db": db,
        "storage": tmp_path,
    }

    app.dependency_overrides.pop(
        get_current_user,
        None,
    )

    db.query(OrderDocument).filter(
        OrderDocument.order_id == order.id
    ).delete()

    db.query(Order).filter(
        Order.id == order.id
    ).delete()

    db.query(User).filter(
        User.id == user.id
    ).delete()

    db.commit()
    db.close()


def sample_extraction():

    return PurchaseOrderExtraction(
        customer_name="Hamza Footwear",
        customer_po_number="HF-PO-1001",
        po_date=None,
        currency="PKR",
        total_amount=45000,
        line_items=[],
        confidence=0.95,
        warnings=[],
    )


def test_upload_document_success(
    document_test_context,
    monkeypatch,
):

    monkeypatch.setattr(
        documents,
        "extract_pdf_text",
        lambda file_path: "Purchase Order test content",
    )

    monkeypatch.setattr(
        documents,
        "extract_purchase_order",
        lambda text: sample_extraction(),
    )

    client = document_test_context["client"]
    order = document_test_context["order"]

    response = client.post(
        f"/api/v1/orders/{order.id}/documents",
        files={
            "file": (
                "purchase_order.pdf",
                b"%PDF-1.4 test",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["extraction_status"] == "extracted"
    assert data["extracted_data"]["customer_po_number"] == (
        "HF-PO-1001"
    )

    assert len(
        list(document_test_context["storage"].glob("*.pdf"))
    ) == 1


def test_upload_rejects_non_pdf(
    document_test_context,
):

    response = document_test_context["client"].post(
        f"/api/v1/orders/{document_test_context['order'].id}/documents",
        files={
            "file": (
                "purchase_order.txt",
                b"test",
                "text/plain",
            )
        },
    )

    assert response.status_code == 415


def test_upload_rejects_empty_file(
    document_test_context,
):

    response = document_test_context["client"].post(
        f"/api/v1/orders/{document_test_context['order'].id}/documents",
        files={
            "file": (
                "purchase_order.pdf",
                b"",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 400


def test_upload_rejects_oversized_file(
    document_test_context,
    monkeypatch,
):

    monkeypatch.setattr(
        settings,
        "max_pdf_size_bytes",
        10,
    )

    response = document_test_context["client"].post(
        f"/api/v1/orders/{document_test_context['order'].id}/documents",
        files={
            "file": (
                "purchase_order.pdf",
                b"%PDF-" + b"x" * 20,
                "application/pdf",
            )
        },
    )

    assert response.status_code == 413


def test_failed_extraction_preserves_document(
    document_test_context,
    monkeypatch,
):

    def fail_extraction(file_path):
        raise ValueError("PDF parsing failed")

    monkeypatch.setattr(
        documents,
        "extract_pdf_text",
        fail_extraction,
    )

    response = document_test_context["client"].post(
        f"/api/v1/orders/{document_test_context['order'].id}/documents",
        files={
            "file": (
                "purchase_order.pdf",
                b"%PDF-1.4 test",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 201
    assert response.json()["extraction_status"] == "failed"

    assert len(
        list(document_test_context["storage"].glob("*.pdf"))
    ) == 1


def test_list_order_documents(
    document_test_context,
    monkeypatch,
):

    monkeypatch.setattr(
        documents,
        "extract_pdf_text",
        lambda file_path: "Purchase Order content",
    )

    monkeypatch.setattr(
        documents,
        "extract_purchase_order",
        lambda text: sample_extraction(),
    )

    client = document_test_context["client"]
    order = document_test_context["order"]

    client.post(
        f"/api/v1/orders/{order.id}/documents",
        files={
            "file": (
                "purchase_order.pdf",
                b"%PDF-1.4 test",
                "application/pdf",
            )
        },
    )

    response = client.get(
        f"/api/v1/orders/{order.id}/documents"
    )

    assert response.status_code == 200
    assert len(response.json()) == 1

def test_pdf_extraction_populates_order_header_fields(
    document_test_context,
    monkeypatch,
):
    monkeypatch.setattr(
        documents,
        "extract_pdf_text",
        lambda file_path: "Purchase Order test content",
    )
    monkeypatch.setattr(
        documents,
        "extract_purchase_order",
        lambda text: sample_extraction(),
    )

    context = document_test_context
    order = context["order"]
    order.customer_name = None
    order.customer_po_number = None
    order.po_date = None
    order.total_amount = None
    context["db"].commit()

    response = context["client"].post(
        f"/api/v1/orders/{order.id}/documents",
        files={
            "file": (
                "purchase_order.pdf",
                b"%PDF-1.4 test",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 201
    context["db"].refresh(order)
    assert order.customer_name == "Hamza Footwear"
    assert order.customer_po_number == "HF-PO-1001"
    assert order.currency == "PKR"
    assert str(order.total_amount) == "45000.00"
