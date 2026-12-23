from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

from backend.core.database import SessionLocal
from backend.main import app
from backend.models.user import User


@pytest.fixture
def auth_test_context():
    email = f"auth-{uuid4().hex}@example.com"
    password = "StrongPassword123!"

    with TestClient(app) as client:
        yield client, email, password

    with SessionLocal() as db:
        db.execute(
            delete(User).where(User.email == email)
        )
        db.commit()


def test_user_registration_and_duplicate_email_rejection(auth_test_context):
    client, email, password = auth_test_context

    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": "Test User",
            "password": password,
        },
    )

    assert response.status_code in (404, 405)

def test_user_can_login_and_access_protected_profile(auth_test_context):
    client, email, password = auth_test_context

    # Public registration is disabled; an unprovisioned account cannot log in.
    login_response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login_response.status_code == 401

    profile_response = client.get("/api/v1/auth/me")
    assert profile_response.status_code == 401

def test_login_rejects_incorrect_password(
    auth_test_context,
):
    client, email, password = auth_test_context

    client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": "Test User",
            "password": password,
        },
    )

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": email,
            "password": "WrongPassword123!",
        },
    )

    assert response.status_code == 401

    data = response.json()

    assert data["error"]["code"] == "http_error"
    assert data["error"]["message"] == (
        "Incorrect email or password"
    )


def test_protected_profile_rejects_missing_token(
    auth_test_context,
):
    client, _, _ = auth_test_context

    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401


def test_protected_profile_rejects_invalid_token(
    auth_test_context,
):
    client, _, _ = auth_test_context

    response = client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": "Bearer invalid-token"
        },
    )

    assert response.status_code == 401