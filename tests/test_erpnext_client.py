from httpx import MockTransport, Response

from backend.core.config import settings
from backend.services.erpnext_client import ERPNextClient


def test_erpnext_client_reads_all_pages(monkeypatch):

    monkeypatch.setattr(
        settings,
        "erpnext_base_url",
        "https://example.frappe.cloud",
    )

    monkeypatch.setattr(
        settings,
        "erpnext_api_key",
        "test-key",
    )

    monkeypatch.setattr(
        settings,
        "erpnext_api_secret",
        "test-secret",
    )

    def handler(request):

        assert request.headers["Authorization"] == (
            "token test-key:test-secret"
        )

        start = int(request.url.params["start"])

        if start == 0:
            return Response(
                200,
                json={
                    "data": [{"name": "ITEM-001"}],
                    "has_next_page": True,
                },
            )

        return Response(
            200,
            json={
                "data": [{"name": "ITEM-002"}],
                "has_next_page": False,
            },
        )

    transport = MockTransport(handler)

    with ERPNextClient(transport=transport) as client:

        result = client.list_documents(
            "Item",
            fields=["name"],
            page_size=1,
        )

    assert len(result) == 2
    assert result[0]["name"] == "ITEM-001"
    assert result[1]["name"] == "ITEM-002"