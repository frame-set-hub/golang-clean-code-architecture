import math
from datetime import UTC, datetime
from types import UnionType
from typing import Any, Union, get_args, get_origin

from bson import ObjectId
from bson.errors import InvalidId
from pydantic import BaseModel
from pymongo import ReturnDocument
from pymongo.collection import Collection

from app.domain.entities.crud.response import DataListResponse, DataResponse
from app.domain.exceptions import CrudError, EntityNotFoundError
from app.domain.repositories.crud import ICRUDRepository
from app.shared.crud.avro_schema import generate_avro_schema

_SENSITIVE_FIELDS = frozenset({"password", "access", "refresh"})


class MongoCRUDRepository(ICRUDRepository):
    """Generic PyMongo CRUD repository for registered MongoDB models."""

    def __init__(self, collection: Collection[dict[str, Any]], model_cls: type[Any]) -> None:
        self._collection = collection
        self._model_cls = model_cls
        self._hidden_fields = (
            frozenset(getattr(model_cls, "hidden_fields", ())) | _SENSITIVE_FIELDS
        )

    def _serialize_doc(self, doc: dict[str, Any]) -> dict[str, Any]:
        serialized: dict[str, Any] = {}
        for key, value in doc.items():
            if key in self._hidden_fields:
                continue
            if key == "_id":
                serialized["id"] = str(value)
                serialized["_id"] = str(value)
            else:
                serialized[key] = value
        return serialized

    def _parse_object_id(self, entity_id: str) -> ObjectId:
        try:
            return ObjectId(entity_id)
        except InvalidId as exc:
            raise CrudError("invalid object id") from exc

    def _unwrap_type(self, annotation: Any) -> Any:
        origin = get_origin(annotation)
        if origin in (Union, UnionType):
            non_none = [arg for arg in get_args(annotation) if arg is not type(None)]
            return self._unwrap_type(non_none[0]) if non_none else str
        return annotation

    def _coerce_filter_value(self, field_name: str, value: Any) -> Any:
        if not (isinstance(self._model_cls, type) and issubclass(self._model_cls, BaseModel)):
            return value
        field_info = self._model_cls.model_fields.get(field_name)
        if field_info is None:
            return value
        target_type = self._unwrap_type(field_info.annotation)
        if target_type is bool:
            if isinstance(value, bool):
                return value
            normalized = str(value).strip().lower()
            if normalized in {"true", "1", "yes"}:
                return True
            if normalized in {"false", "0", "no"}:
                return False
            raise CrudError(f"invalid boolean value for {field_name}")
        if target_type is int:
            try:
                return int(value)
            except (TypeError, ValueError) as exc:
                raise CrudError(f"invalid integer value for {field_name}") from exc
        if target_type is float:
            try:
                return float(value)
            except (TypeError, ValueError) as exc:
                raise CrudError(f"invalid numeric value for {field_name}") from exc
        return value

    def _build_filter(self, filters: dict[str, Any] | None) -> dict[str, Any]:
        if not filters:
            return {}
        allowed_fields: set[str] | None = None
        if isinstance(self._model_cls, type) and issubclass(self._model_cls, BaseModel):
            allowed_fields = set(self._model_cls.model_fields.keys()) - set(self._hidden_fields)

        mongo_filter: dict[str, Any] = {}
        for key, raw_value in filters.items():
            if key in self._hidden_fields:
                continue
            if allowed_fields is not None and key not in allowed_fields:
                continue
            if key in {"_id", "id"}:
                mongo_filter["_id"] = self._parse_object_id(str(raw_value))
            else:
                mongo_filter[key] = self._coerce_filter_value(key, raw_value)
        return mongo_filter

    def get_one_by_id(self, entity_id: str) -> DataResponse:
        object_id = self._parse_object_id(entity_id)
        doc = self._collection.find_one({"_id": object_id})
        if doc is None:
            raise EntityNotFoundError("record not found")

        return DataResponse(
            code=200,
            data=self._serialize_doc(doc),
            message="",
            data_schema=self.describe_datasource("detail"),
        )

    def get_list(
        self,
        page_number: int,
        page_size: int,
        filters: dict[str, Any] | None = None,
    ) -> DataListResponse:
        if page_size <= 0:
            page_size = 10
        elif page_size > 1000:
            page_size = 1000

        if page_number < 1:
            page_number = 1

        mongo_filter = self._build_filter(filters)
        total_data = int(self._collection.count_documents(mongo_filter))
        total_page = math.ceil(total_data / page_size) if total_data > 0 else 0

        skip = (page_number - 1) * page_size
        docs = list(
            self._collection.find(mongo_filter)
            .sort("_id", 1)
            .skip(skip)
            .limit(page_size)
        )

        return DataListResponse(
            code=200,
            data=[self._serialize_doc(doc) for doc in docs],
            page=page_number,
            page_size=page_size,
            total_page=total_page,
            total_data=total_data,
            message="",
            data_schema=self.describe_datasource("list"),
        )

    def _sanitize_write_payload(self, payload: dict[str, Any]) -> dict[str, Any]:
        protected = self._hidden_fields | {"_id", "id", "created_at", "updated_at"}
        allowed_fields: set[str] | None = None
        if isinstance(self._model_cls, type) and issubclass(self._model_cls, BaseModel):
            allowed_fields = set(self._model_cls.model_fields.keys()) - protected

        cleaned: dict[str, Any] = {}
        for key, value in payload.items():
            if key in protected or key.startswith("$"):
                continue
            if allowed_fields is not None and key not in allowed_fields:
                continue
            cleaned[key] = value
        return cleaned

    def create(self, payload: dict[str, Any]) -> DataResponse:
        clean_payload = self._sanitize_write_payload(payload)
        now = datetime.now(UTC)
        doc = {**clean_payload, "created_at": now, "updated_at": now}
        result = self._collection.insert_one(doc)
        created = self._collection.find_one({"_id": result.inserted_id})
        return DataResponse(
            code=200,
            data=self._serialize_doc(created or {**doc, "_id": result.inserted_id}),
            message="",
            data_schema=None,
        )

    def update(self, entity_id: str, payload: dict[str, Any]) -> DataResponse:
        object_id = self._parse_object_id(entity_id)
        clean_payload = self._sanitize_write_payload(payload)
        updated = self._collection.find_one_and_update(
            {"_id": object_id},
            {"$set": {**clean_payload, "updated_at": datetime.now(UTC)}},
            return_document=ReturnDocument.AFTER,
        )
        if updated is None:
            raise EntityNotFoundError("record not found")
        return DataResponse(
            code=200,
            data=self._serialize_doc(updated),
            message="",
            data_schema=None,
        )

    def upsert(self, filters: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
        clean_payload = self._sanitize_write_payload(payload)
        now = datetime.now(UTC)
        updated = self._collection.find_one_and_update(
            self._build_filter(filters),
            {
                "$set": {**clean_payload, "updated_at": now},
                "$setOnInsert": {"created_at": now},
            },
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        return self._serialize_doc(updated or clean_payload)

    def delete(self, entity_id: str) -> None:
        object_id = self._parse_object_id(entity_id)
        result = self._collection.delete_one({"_id": object_id})
        if result.deleted_count == 0:
            raise EntityNotFoundError("record not found")

    def describe_datasource(self, schema: str = "detail") -> dict[str, Any]:
        _ = schema
        return generate_avro_schema(self._model_cls)
