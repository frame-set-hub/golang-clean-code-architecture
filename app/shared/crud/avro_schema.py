from datetime import date, datetime
from types import UnionType
from typing import Any, Union, get_args, get_origin

from pydantic import BaseModel
from sqlalchemy import (
    JSON,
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
)
from sqlalchemy import (
    inspect as sa_inspect,
)

from app.shared.converter import to_crud_slug


def _sqlalchemy_type_to_avro(col_type: Any) -> str:
    if isinstance(col_type, BigInteger):
        return "long"
    if isinstance(col_type, (Integer, SmallInteger)):
        return "int"
    if isinstance(col_type, Boolean):
        return "boolean"
    if isinstance(col_type, (DateTime, Date)):
        return "datetime"
    if isinstance(col_type, JSON):
        return "map"
    if isinstance(col_type, (Float, Numeric)):
        return "double"
    if isinstance(col_type, (String, Text)):
        return "string"
    return "string"


def _python_type_to_avro(annotation: Any) -> str:
    origin = get_origin(annotation)
    if origin in (Union, UnionType):
        non_none = [arg for arg in get_args(annotation) if arg is not type(None)]
        if non_none:
            return _python_type_to_avro(non_none[0])
        return "string"
    if origin is dict:
        return "map"
    if origin is list:
        return "array"
    if annotation is bool:
        return "boolean"
    if annotation is int:
        return "int"
    if annotation is float:
        return "double"
    if annotation in (datetime, date):
        return "datetime"
    if annotation is dict:
        return "map"
    if annotation is str:
        return "string"
    return "string"


def generate_avro_schema(model_cls: type[Any]) -> dict[str, Any]:
    """Generate an Avro-like record schema from a SQLAlchemy or Pydantic model."""
    hidden_fields: frozenset[str] = frozenset(getattr(model_cls, "hidden_fields", ()))
    fields: list[dict[str, Any]] = []

    if hasattr(model_cls, "__table__"):
        mapper = sa_inspect(model_cls)
        for column in mapper.columns:
            if column.key in hidden_fields:
                continue
            fields.append(
                {
                    "name": column.key,
                    "type": _sqlalchemy_type_to_avro(column.type),
                }
            )
    elif isinstance(model_cls, type) and issubclass(model_cls, BaseModel):
        for field_name, field_info in model_cls.model_fields.items():
            if field_name in hidden_fields:
                continue
            fields.append(
                {
                    "name": field_name,
                    "type": _python_type_to_avro(field_info.annotation),
                }
            )

    return {
        "type": "record",
        "name": to_crud_slug(model_cls.__name__),
        "fields": fields,
    }
