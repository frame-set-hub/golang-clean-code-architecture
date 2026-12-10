from abc import ABC, abstractmethod
from typing import Any

from app.domain.entities.crud.response import DataListResponse, DataResponse
from app.domain.models.user import UserPermissionModel
from app.domain.repositories.crud import ICRUDRepositoryFactory


class ICRUDUsecase(ABC):
    """Port defining application use cases for generic CRUD and schema inspection."""

    @abstractmethod
    def retrieve(
        self,
        user_permission: UserPermissionModel | None,
        entity_model_slug: str,
        entity_id: str,
    ) -> DataResponse:
        """Fetch a single entity by id."""

    @abstractmethod
    def retrieve_list(
        self,
        user_permission: UserPermissionModel | None,
        entity_model_slug: str,
        page_number: int,
        page_size: int,
        filters: dict[str, Any] | None = None,
    ) -> DataListResponse:
        """Fetch a paginated and filtered list of entities."""

    @abstractmethod
    def create(
        self,
        user_permission: UserPermissionModel | None,
        entity_model_slug: str,
        payload: dict[str, Any],
    ) -> DataResponse:
        """Create an entity record."""

    @abstractmethod
    def update(
        self,
        user_permission: UserPermissionModel | None,
        entity_model_slug: str,
        entity_id: str,
        payload: dict[str, Any],
    ) -> DataResponse:
        """Update an existing entity record."""

    @abstractmethod
    def delete(
        self,
        user_permission: UserPermissionModel | None,
        entity_model_slug: str,
        entity_id: str,
    ) -> None:
        """Delete an entity record."""

    @abstractmethod
    def describe_datasource(
        self,
        entity_model_slug: str,
        schema: str = "detail",
    ) -> dict[str, Any]:
        """Return an Avro-like schema description for the registered model."""


class CrudUsecase(ICRUDUsecase):
    """Generic CRUD use case delegating to a datasource-appropriate repository."""

    def __init__(self, repository_factory: ICRUDRepositoryFactory) -> None:
        self._repository_factory = repository_factory

    def retrieve(
        self,
        user_permission: UserPermissionModel | None,
        entity_model_slug: str,
        entity_id: str,
    ) -> DataResponse:
        repository = self._repository_factory.get_repository(entity_model_slug)
        return repository.get_one_by_id(entity_id)

    def retrieve_list(
        self,
        user_permission: UserPermissionModel | None,
        entity_model_slug: str,
        page_number: int,
        page_size: int,
        filters: dict[str, Any] | None = None,
    ) -> DataListResponse:
        repository = self._repository_factory.get_repository(entity_model_slug)
        return repository.get_list(page_number, page_size, filters)

    def create(
        self,
        user_permission: UserPermissionModel | None,
        entity_model_slug: str,
        payload: dict[str, Any],
    ) -> DataResponse:
        repository = self._repository_factory.get_repository(entity_model_slug)
        return repository.create(payload)

    def update(
        self,
        user_permission: UserPermissionModel | None,
        entity_model_slug: str,
        entity_id: str,
        payload: dict[str, Any],
    ) -> DataResponse:
        repository = self._repository_factory.get_repository(entity_model_slug)
        return repository.update(entity_id, payload)

    def delete(
        self,
        user_permission: UserPermissionModel | None,
        entity_model_slug: str,
        entity_id: str,
    ) -> None:
        repository = self._repository_factory.get_repository(entity_model_slug)
        repository.delete(entity_id)

    def describe_datasource(
        self,
        entity_model_slug: str,
        schema: str = "detail",
    ) -> dict[str, Any]:
        repository = self._repository_factory.get_repository(entity_model_slug)
        return repository.describe_datasource(schema)
