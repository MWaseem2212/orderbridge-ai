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


def test_user_registration_and_duplicate_email_rejection(
    auth_test_context,
):
    client, email, password = auth_test_context

    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": "Test User",
            "password": password,
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["email"] == email
    assert data["full_name"] == "Test User"
    assert data["is_active"] is True
    assert "hashed_password" not in data

    duplicate_response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": "Another User",
            "password": password,
        },
    )

    assert duplicate_response.status_code == 409


def test_user_can_login_and_access_protected_profile(
    auth_test_context,
):
    client, email, password = auth_test_context

    registration_response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": "Test User",
            "password": password,
        },
    )

    assert registration_response.status_code == 201

    login_response = client.post(
        "/api/v1/auth/login",
        json={
            "email": email,
            "password": password,
        },
    )

    assert login_response.status_code == 200

    token_data = login_response.json()

    assert token_data["token_type"] == "bearer"
    assert token_data["access_token"]

    response = client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": (
                f"Bearer {token_data['access_token']}"
            )
        },
    )

    assert response.status_code == 200
    assert response.json()["email"] == email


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