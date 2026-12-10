import logging

from app.config.crud_models import CRUD_MODELS
from app.config.settings import Settings
from app.domain.entities.crud.models import DatasourceType
from app.domain.models.base import Base
from app.infrastructure.database.postgres.connector import PostgresConnector

logger = logging.getLogger(__name__)


def run_migrations(settings: Settings | None = None) -> list[str]:
    """Create database tables for all registered PostgreSQL models."""
    resolved_settings = settings or Settings()
    connector = PostgresConnector(resolved_settings.sqlalchemy_database_url)
    migrated_tables: list[str] = []
    try:
        postgres_models = [
            model for model in CRUD_MODELS if model.datasource == DatasourceType.POSTGRESQL
        ]
        tables = [model.__table__ for model in postgres_models]
        Base.metadata.create_all(bind=connector.engine, tables=tables)
        for model in postgres_models:
            migrated_tables.append(model.table_name)
            print(f"Migrate table: {model.table_name}")
        logger.info("Migration success: %s", ", ".join(migrated_tables))
        return migrated_tables
    finally:
        connector.close()


if __name__ == "__main__":
    run_migrations()
