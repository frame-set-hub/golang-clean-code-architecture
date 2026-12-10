"""CRUD domain entities."""

from app.domain.entities.crud.models import DatasourceType, ICRUDDataModel
from app.domain.entities.crud.response import DataListResponse, DataResponse

__all__ = [
    "DataListResponse",
    "DataResponse",
    "DatasourceType",
    "ICRUDDataModel",
]
