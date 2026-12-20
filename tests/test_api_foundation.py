from fastapi.testclient import TestClient

from backend.main import app


client = TestClient(app)


def test_versioned_health_check_confirms_database_connection():
    response = client.get("/api/v1/health")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "ok"
    assert data["service"] == "orderbridge-ai-backend"
    assert data["database"] == "connected"


def test_unknown_endpoint_returns_standardized_error():
    response = client.get("/api/v1/unknown-endpoint")

    assert response.status_code == 404

    data = response.json()

    assert data["error"]["code"] == "http_error"
    assert data["error"]["message"] == "Not Found"
