from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from dotenv import load_dotenv
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]

load_dotenv(PROJECT_ROOT / ".env", override=False)


class Settings(BaseSettings):
    app_name: str = "OrderBridge AI API"
    app_env: str = "development"
    debug: bool = True

    postgres_db: str = "orderbridge_ai"
    postgres_user: str = "orderbridge_app"
    postgres_password: str = Field(min_length=1)
    postgres_host: str = "127.0.0.1"
    postgres_port: int = Field(default=5432, gt=0, le=65535)
    postgres_ssl_mode: Literal[
        "disable",
        "allow",
        "prefer",
        "require",
        "verify-ca",
        "verify-full",
    ] = "prefer"

    log_level: str = "INFO"

    jwt_secret_key: str = Field(min_length=32)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(
        default=30,
        gt=0,
        le=1440,
    )

    cors_allowed_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ]
    )

    groq_api_key: str | None = None
    groq_model: str = "openai/gpt-oss-20b"

    pdf_storage_dir: Path = (
        PROJECT_ROOT / "storage" / "purchase_orders"
    )

    max_pdf_size_bytes: int = Field(
        default=10 * 1024 * 1024,
        gt=0,
    )

    erpnext_base_url: str | None = None
    erpnext_api_key: str | None = None
    erpnext_api_secret: str | None = None

    erpnext_customer_group: str = "Commercial"
    erpnext_territory: str = "Pakistan"
    erpnext_price_list: str = "Standard Selling"
    erpnext_warehouse: str = "Finished Goods - OBT"

    erpnext_timeout_seconds: int = Field(
        default=20,
        gt=0,
        le=120,
    )

    @model_validator(mode="after")
    def validate_production_configuration(self):
        if self.app_env.strip().lower() != "production":
            return self

        if self.debug:
            raise ValueError(
                "DEBUG must be false in production."
            )

        secret = self.jwt_secret_key.strip().lower()

        if any(
            marker in secret
            for marker in (
                "replace_with",
                "your_",
                "change_me",
                "example",
            )
        ):
            raise ValueError(
                "JWT_SECRET_KEY must be replaced with a real secret."
            )

        if self.postgres_ssl_mode not in (
            "require",
            "verify-ca",
            "verify-full",
        ):
            raise ValueError(
                "Production PostgreSQL connections must use SSL."
            )

        if not self.cors_allowed_origins:
            raise ValueError(
                "Production CORS origins must be configured."
            )

        for origin in self.cors_allowed_origins:
            parsed = urlsplit(origin)

            if (
                parsed.scheme != "https"
                or not parsed.netloc
                or parsed.path
                or parsed.query
                or parsed.fragment
                or parsed.username
                or parsed.password
                or "*" in origin
                or parsed.hostname in (
                    "localhost",
                    "127.0.0.1",
                    "::1",
                )
            ):
                raise ValueError(
                    "Production CORS origins must be exact HTTPS origins "
                    "without paths, wildcards, or localhost."
                )

        return self

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


settings = Settings()
