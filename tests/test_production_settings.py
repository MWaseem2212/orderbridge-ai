import pytest
from pydantic import ValidationError

from backend.core.config import Settings


PRODUCTION_SETTINGS = {
    "app_name": "OrderBridge AI API",
    "app_env": "production",
    "debug": False,
    "postgres_db": "orderbridge_ai",
    "postgres_user": "orderbridge_app",
    "postgres_password": "test-database-password",
    "postgres_host": "db.example.supabase.co",
    "postgres_port": 5432,
    "postgres_ssl_mode": "require",
    "jwt_secret_key": "a" * 64,
    "cors_allowed_origins": [
        "https://orderbridge.example.com",
    ],
}


def build_settings(**overrides):
    values = {
        **PRODUCTION_SETTINGS,
        **overrides,
    }

    return Settings(
        _env_file=None,
        **values,
    )


def test_valid_production_configuration_is_accepted():
    settings = build_settings()

    assert settings.app_env == "production"
    assert settings.debug is False
    assert settings.postgres_ssl_mode == "require"
    assert settings.cors_allowed_origins == [
        "https://orderbridge.example.com",
    ]


@pytest.mark.parametrize(
    "overrides",
    [
        {"debug": True},
        {"postgres_ssl_mode": "prefer"},
        {"jwt_secret_key": "replace_with_a_real_secret_value_123456"},
        {"cors_allowed_origins": []},
        {"cors_allowed_origins": ["*"]},
        {"cors_allowed_origins": ["http://orderbridge.example.com"]},
        {"cors_allowed_origins": ["http://localhost:3000"]},
        {"cors_allowed_origins": ["https://example.com/api"]},
    ],
)
def test_unsafe_production_configuration_is_rejected(overrides):
    with pytest.raises(ValidationError):
        build_settings(**overrides)


def test_development_configuration_keeps_local_defaults():
    settings = Settings(
        _env_file=None,
        postgres_password="local-test-password",
        jwt_secret_key="d" * 32,
    )

    assert settings.app_env == "development"
    assert settings.debug is True
    assert "http://localhost:3000" in settings.cors_allowed_origins
