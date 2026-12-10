from urllib.parse import quote_plus

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_HOST: str = "127.0.0.1"
    APP_PORT: int = 3000
    APP_NAME: str = "FASTAPI CLEAN ARCHITECTURE APP"
    APP_VERSION: str = "0.0.1"

    APP_POSTGRES_DB_NAME: str = "postgres"
    APP_POSTGRES_DB_USER: str = "postgres"
    APP_POSTGRES_DB_PASSWORD: str = "golang-first-api"
    APP_POSTGRES_DB_HOST: str = "localhost"
    APP_POSTGRES_DB_PORT: int = 5432

    APP_MONGODB_DB_ATLAS_URI: str = (
        "mongodb://root:golang-first-api@127.0.0.1:27017/"
        "?authMechanism=SCRAM-SHA-1&authSource=admin"
    )
    APP_MONGODB_DB_NAME: str = "golang_cleancode_example"

    APP_SECRET_KEY: str = "dev-only-secret-key-change-me-32b!"
    APP_JWT_ACCESS_EXPIRES: int = 86400
    APP_JWT_REFRESH_EXPIRES: int = 172800

    APP_DATABASE_URL: str | None = None

    @property
    def sqlalchemy_database_url(self) -> str:
        """Return explicit APP_DATABASE_URL override or build PostgreSQL DSN."""
        if self.APP_DATABASE_URL:
            return self.APP_DATABASE_URL
        user = quote_plus(self.APP_POSTGRES_DB_USER)
        password = quote_plus(self.APP_POSTGRES_DB_PASSWORD)
        return (
            f"postgresql+psycopg://{user}:{password}"
            f"@{self.APP_POSTGRES_DB_HOST}:{self.APP_POSTGRES_DB_PORT}/{self.APP_POSTGRES_DB_NAME}"
        )
