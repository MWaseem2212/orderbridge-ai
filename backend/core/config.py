from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]


load_dotenv(PROJECT_ROOT / ".env", override=False)


class Settings(BaseSettings):
    app_name: str = "OrderBridge AI API"
    app_env: str = "development"
    debug: bool = True

    postgres_db: str = "orderbridge_ai"
    postgres_user: str = "orderbridge_app"
    postgres_password: str
    postgres_host: str = "127.0.0.1"
    postgres_port: int = 5432

    log_level: str = "INFO"

    jwt_secret_key: str = Field(min_length=32)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(
        default=30,
        gt=0,
        le=1440,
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

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


settings = Settings()
