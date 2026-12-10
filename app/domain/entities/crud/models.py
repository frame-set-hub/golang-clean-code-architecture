from enum import StrEnum
from typing import ClassVar, Protocol, runtime_checkable


class DatasourceType(StrEnum):
    """Supported backing datastores for registered CRUD models."""

    POSTGRESQL = "postgresql"
    MONGODB = "mongodb"


@runtime_checkable
class ICRUDDataModel(Protocol):
    """Contract implemented by models registered in the CRUD model registry."""

    table_name: ClassVar[str]
    datasource: ClassVar[DatasourceType]
    crud_exposed: ClassVar[bool]
    hidden_fields: ClassVar[frozenset[str]]
