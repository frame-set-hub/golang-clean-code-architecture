from datetime import datetime
from typing import ClassVar

import pytest
from app.domain.exceptions import InvalidPasswordError
from app.domain.models.user import UserModel, UserPermissionModel
from app.shared.authentication.jwt import BcryptPasswordHasher
from app.shared.converter import camel_to_snake, to_crud_slug
from app.shared.crud.avro_schema import generate_avro_schema
from pydantic import BaseModel


def test_slug_converters() -> None:
    assert camel_to_snake("UserModel") == "user_model"
    assert camel_to_snake("user_tokens") == "user_tokens"
    assert camel_to_snake("HTTPServer") == "http_server"

    assert to_crud_slug("UserModel") == "user-model"
    assert to_crud_slug("user_tokens") == "user-tokens"
    assert to_crud_slug("user_permissions") == "user-permissions"
    assert to_crud_slug("users") == "users"


def test_avro_schema_skips_hidden_fields() -> None:
    user_schema = generate_avro_schema(UserModel)
    assert user_schema["type"] == "record"
    assert user_schema["name"] == "user-model"

    field_types = {field["name"]: field["type"] for field in user_schema["fields"]}
    assert "password" not in field_types
    assert field_types["id"] == "int"
    assert field_types["email"] == "string"
    assert field_types["created_at"] == "datetime"

    perm_schema = generate_avro_schema(UserPermissionModel)
    assert perm_schema["name"] == "user-permission-model"
    assert {f["name"] for f in perm_schema["fields"]} == {
        "id",
        "user_id",
        "permission",
        "updated_at",
    }


def test_avro_schema_supports_pydantic_model() -> None:
    class SampleDocument(BaseModel):
        hidden_fields: ClassVar[frozenset[str]] = frozenset({"internal_secret"})

        title: str
        count: int
        active: bool
        meta: dict[str, str]
        created_at: datetime
        internal_secret: str

    schema = generate_avro_schema(SampleDocument)
    assert schema["name"] == "sample-document"
    fields = {field["name"]: field["type"] for field in schema["fields"]}
    assert fields == {
        "title": "string",
        "count": "int",
        "active": "boolean",
        "meta": "map",
        "created_at": "datetime",
    }


def test_bcrypt_hash_cost_10_and_verify() -> None:
    hasher = BcryptPasswordHasher(rounds=10)
    hashed = hasher.hash_password("s3cr3t-password")

    assert hashed != "s3cr3t-password"
    assert hashed.startswith("$2b$10$")
    assert hasher.verify_password("s3cr3t-password", hashed) is True
    assert hasher.verify_password("wrong-password", hashed) is False
    assert hasher.verify_password("anything", "corrupted-hash") is False
    assert hasher.verify_password("a" * 73, hashed) is False

    with pytest.raises(InvalidPasswordError, match="72 bytes"):
        hasher.hash_password("a" * 73)
