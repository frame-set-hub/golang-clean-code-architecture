import logging
import math
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Float,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    func,
    select,
)
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.domain.entities.crud.response import DataListResponse, DataResponse
from app.domain.exceptions import CrudError, EntityNotFoundError
from app.domain.repositories.crud import ICRUDRepository
from app.shared.crud.avro_schema import generate_avro_schema

logger = logging.getLogger(__name__)
_SENSITIVE_COLUMNS = frozenset({"password", "access", "refresh"})


class PostgresCRUDRepository(ICRUDRepository):
    """Generic SQLAlchemy CRUD repository for registered PostgreSQL models."""

    def __init__(self, session: Session, model_cls: type[Any]) -> None:
        self._session = session
        self._model_cls = model_cls
        self._mapper = sa_inspect(model_cls)
        self._hidden_fields = (
            frozenset(getattr(model_cls, "hidden_fields", ())) | _SENSITIVE_COLUMNS
        )

    @contextmanager
    def _db_guard(self) -> Iterator[None]:
        try:
            yield
        except SQLAlchemyError as exc:
            logger.exception("PostgreSQL CRUD query failed")
            self._session.rollback()
            raise CrudError("invalid query") from exc

    def _primary_key_column(self) -> Any:
        pk_cols = list(self._mapper.primary_key)
        if not pk_cols:
            raise CrudError("model has no primary key")
        return pk_cols[0]

    def _coerce_column_value(self, column: Any, value: Any) -> Any:
        col_type = column.type
        if isinstance(col_type, (Integer, BigInteger, SmallInteger)):
            if isinstance(value, bool):
                raise CrudError(f"invalid integer value for {column.key}")
            try:
                return int(value)
            except (TypeError, ValueError) as exc:
                raise CrudError(f"invalid integer value for {column.key}") from exc

        if isinstance(col_type, Boolean):
            if isinstance(value, bool):
                return value
            normalized = str(value).strip().lower()
            if normalized in {"true", "1", "yes"}:
                return True
            if normalized in {"false", "0", "no"}:
                return False
            raise CrudError(f"invalid boolean value for {column.key}")

        if isinstance(col_type, (Float, Numeric)):
            if isinstance(value, bool):
                raise CrudError(f"invalid numeric value for {column.key}")
            try:
                return float(value)
            except (TypeError, ValueError) as exc:
                raise CrudError(f"invalid numeric value for {column.key}") from exc

        if isinstance(col_type, DateTime):
            if isinstance(value, datetime):
                return value
            if isinstance(value, str):
                raw = value.strip()
                if raw.endswith(("Z", "z")):
                    raw = f"{raw[:-1]}+00:00"
                try:
                    return datetime.fromisoformat(raw)
                except ValueError as exc:
                    raise CrudError(f"invalid datetime value for {column.key}") from exc
            raise CrudError(f"invalid datetime value for {column.key}")

        if isinstance(col_type, Date):
            if isinstance(value, date) and not isinstance(value, datetime):
                return value
            if isinstance(value, str):
                try:
                    return date.fromisoformat(value.strip())
                except ValueError as exc:
                    raise CrudError(f"invalid date value for {column.key}") from exc
            raise CrudError(f"invalid date value for {column.key}")

        if isinstance(col_type, (String, Text)):
            return value if isinstance(value, str) else str(value)

        raise CrudError(f"unsupported filter type for {column.key}")

    def _writable_columns(self) -> dict[str, Any]:
        pk_col = self._primary_key_column()
        protected = self._hidden_fields | {pk_col.key, "created_at", "updated_at"}
        return {
            col.key: col
            for col in self._mapper.columns
            if col.key not in protected
        }

    def _clean_write_payload(self, payload: dict[str, Any]) -> dict[str, Any]:
        writable = self._writable_columns()
        cleaned: dict[str, Any] = {}
        for key, value in payload.items():
            column = writable.get(key)
            if column is None:
                continue
            if value is None:
                if column.nullable:
                    cleaned[key] = None
                    continue
                raise CrudError(f"null value is not allowed for {column.key}")
            cleaned[key] = self._coerce_column_value(column, value)
        return cleaned

    def _build_filter_clauses(self, filters: dict[str, Any] | None) -> list[Any]:
        visible_columns = {
            col.key: col
            for col in self._mapper.columns
            if col.key not in self._hidden_fields
        }
        clauses = []
        for key, raw_value in (filters or {}).items():
            column = visible_columns.get(key)
            if column is None:
                continue
            clauses.append(column == self._coerce_column_value(column, raw_value))
        return clauses

    def _serialize_row(self, row: Any) -> dict[str, Any]:
        return {
            col.key: getattr(row, col.key)
            for col in self._mapper.columns
            if col.key not in self._hidden_fields
        }

    def get_one_by_id(self, entity_id: str) -> DataResponse:
        pk_col = self._primary_key_column()
        parsed_id = self._coerce_column_value(pk_col, entity_id)
        with self._db_guard():
            row = self._session.scalar(select(self._model_cls).where(pk_col == parsed_id))
        if row is None:
            raise EntityNotFoundError("record not found")

        return DataResponse(
            code=200,
            data=self._serialize_row(row),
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

        clauses = self._build_filter_clauses(filters)

        pk_col = self._primary_key_column()
        count_stmt = select(func.count()).select_from(self._model_cls).where(*clauses)
        list_stmt = (
            select(self._model_cls)
            .where(*clauses)
            .order_by(pk_col.asc())
            .offset((page_number - 1) * page_size)
            .limit(page_size)
        )

        with self._db_guard():
            total_data = int(self._session.scalar(count_stmt) or 0)
            rows = self._session.scalars(list_stmt).all()

        total_page = math.ceil(total_data / page_size) if total_data > 0 else 0

        return DataListResponse(
            code=200,
            data=[self._serialize_row(row) for row in rows],
            page=page_number,
            page_size=page_size,
            total_page=total_page,
            total_data=total_data,
            message="",
            data_schema=self.describe_datasource("list"),
        )

    def create(self, payload: dict[str, Any]) -> DataResponse:
        clean_payload = self._clean_write_payload(payload)
        instance = self._model_cls(**clean_payload)
        with self._db_guard():
            self._session.add(instance)
            self._session.commit()
            self._session.refresh(instance)
        return DataResponse(
            code=200,
            data=self._serialize_row(instance),
            message="",
            data_schema=None,
        )

    def update(self, entity_id: str, payload: dict[str, Any]) -> DataResponse:
        pk_col = self._primary_key_column()
        parsed_id = self._coerce_column_value(pk_col, entity_id)
        clean_payload = self._clean_write_payload(payload)
        with self._db_guard():
            instance = self._session.scalar(select(self._model_cls).where(pk_col == parsed_id))
            if instance is None:
                raise EntityNotFoundError("record not found")
            for key, value in clean_payload.items():
                setattr(instance, key, value)
            self._session.commit()
            self._session.refresh(instance)
        return DataResponse(
            code=200,
            data=self._serialize_row(instance),
            message="",
            data_schema=None,
        )

    def upsert(self, filters: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
        clauses = self._build_filter_clauses(filters)
        clean_payload = self._clean_write_payload(payload)
        with self._db_guard():
            existing = (
                self._session.scalar(select(self._model_cls).where(*clauses))
                if clauses
                else None
            )
            if existing is not None:
                for key, value in clean_payload.items():
                    setattr(existing, key, value)
                self._session.commit()
                self._session.refresh(existing)
                return self._serialize_row(existing)

            created = self._model_cls(**clean_payload)
            self._session.add(created)
            self._session.commit()
            self._session.refresh(created)
            return self._serialize_row(created)

    def delete(self, entity_id: str) -> None:
        pk_col = self._primary_key_column()
        parsed_id = self._coerce_column_value(pk_col, entity_id)
        with self._db_guard():
            instance = self._session.scalar(select(self._model_cls).where(pk_col == parsed_id))
            if instance is None:
                raise EntityNotFoundError("record not found")
            self._session.delete(instance)
            self._session.commit()

    def describe_datasource(self, schema: str = "detail") -> dict[str, Any]:
        _ = schema
        return generate_avro_schema(self._model_cls)
