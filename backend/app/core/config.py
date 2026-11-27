"""Application settings and configuration."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "BunkOS Backend"
    VERSION: str = "0.1.0"
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = "development"

    # Localization defaults per SRS §1.2 & DEC-003
    DEFAULT_COUNTRY: str = "IN"
    DEFAULT_CURRENCY: str = "INR"
    DEFAULT_TIMEZONE: str = "Asia/Kolkata"

    # Security & Authentication
    SECRET_KEY: str = "bunkos_super_secret_dev_key_must_override_in_production_32_chars_min"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Database configuration
    POSTGRES_SERVER: str = "host.docker.internal"
    POSTGRES_PORT: int = 5433
    POSTGRES_DB: str = "bunkos_db"
    POSTGRES_USER: str = "bunkos_app"
    POSTGRES_PASSWORD: str = "SANASAMREEN"

    # Schema migration user (for migrations / DDL only)
    MIGRATOR_USER: str = "bunkos_migrator"
    MIGRATOR_PASSWORD: str = "migrator_dev_secret"

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}@"
            f"{self.POSTGRES_SERVER}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @property
    def migrator_database_url(self) -> str:
        # Use the same host/port as the runtime DB; no SSL needed locally
        return (
            f"postgresql+asyncpg://{self.MIGRATOR_USER}:{self.MIGRATOR_PASSWORD}@"
            f"{self.POSTGRES_SERVER}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


settings = Settings()
