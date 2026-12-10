from collections.abc import Callable, Sequence
from typing import Any

from pymongo.database import Database
from sqlalchemy.orm import Session

from app.domain.entities.crud.models import DatasourceType, ICRUDDataModel
from app.domain.exceptions import EntityNotFoundError, UnsupportedDatasourceError
from app.domain.repositories.crud import ICRUDRepository, ICRUDRepositoryFactory
from app.interface.repositories.mongodb.crud_repository import MongoCRUDRepository
from app.interface.repositories.postgres.crud_repository import PostgresCRUDRepository
from app.shared.converter import to_crud_slug


class CrudRepositoryFactory(ICRUDRepositoryFactory):
    """Resolves a CRUD model slug to the matching datasource repository."""

    def __init__(
        self,
        models: Sequence[type[ICRUDDataModel]],
        postgres_session: Session | None = None,
        mongo_database: (
            Database[dict[str, Any]] | Callable[[], Database[dict[str, Any]]] | None
        ) = None,
    ) -> None:
        self._model_map: dict[str, type[ICRUDDataModel]] = {
            to_crud_slug(model.table_name): model for model in models
        }
        self._postgres_session = postgres_session
        self._mongo_database = mongo_database

    def get_repository(self, entity_model_slug: str) -> ICRUDRepository:
        slug = entity_model_slug.strip()
        model_cls = self._model_map.get(slug)
        if model_cls is None or not getattr(model_cls, "crud_exposed", True):
            raise EntityNotFoundError("Entity model not found")

        datasource = model_cls.datasource
        if datasource == DatasourceType.POSTGRESQL:
            if self._postgres_session is None:
                raise UnsupportedDatasourceError("PostgreSQL session is not configured")
            return PostgresCRUDRepository(session=self._postgres_session, model_cls=model_cls)

        if datasource == DatasourceType.MONGODB:
            if self._mongo_database is None:
                raise UnsupportedDatasourceError("MongoDB database is not configured")
            database = (
                self._mongo_database()
                if callable(self._mongo_database)
                else self._mongo_database
            )
            collection = database[model_cls.table_name]
            return MongoCRUDRepository(collection=collection, model_cls=model_cls)

        raise UnsupportedDatasourceError("Datasource not supported")
