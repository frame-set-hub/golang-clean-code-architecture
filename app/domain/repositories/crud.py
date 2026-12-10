from abc import ABC, abstractmethod
from typing import Any

from app.domain.entities.crud.response import DataListResponse, DataResponse


class ICRUDRepository(ABC):
    """Abstract generic CRUD repository port."""

    @abstractmethod
    def get_one_by_id(self, entity_id: str) -> DataResponse:
        """Retrieve a single record by primary key."""

    @abstractmethod
    def get_list(
        self,
        page_number: int,
        page_size: int,
        filters: dict[str, Any] | None = None,
    ) -> DataListResponse:
        """Retrieve a paginated, optionally filtered list of records."""

    @abstractmethod
    def create(self, payload: dict[str, Any]) -> DataResponse:
        """Create a record."""

    @abstractmethod
    def update(self, entity_id: str, payload: dict[str, Any]) -> DataResponse:
        """Update an existing record."""

    @abstractmethod
    def upsert(self, filters: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
        """Insert or update a matching record."""

    @abstractmethod
    def delete(self, entity_id: str) -> None:
        """Delete a record by primary key."""

    @abstractmethod
    def describe_datasource(self, schema: str = "detail") -> dict[str, Any]:
        """Return an Avro-like schema description for the underlying model."""


class ICRUDRepositoryFactory(ABC):
    """Abstract factory resolving an entity slug to an ICRUDRepository."""

    @abstractmethod
    def get_repository(self, entity_model_slug: str) -> ICRUDRepository:
        """Return a CRUD repository for the given model slug."""
