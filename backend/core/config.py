from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]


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

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


settings = Settings()
