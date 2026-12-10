from typing import ClassVar

import mongomock
import pytest
from app.domain.entities.crud.models import DatasourceType
from app.domain.exceptions import CrudError, EntityNotFoundError
from app.interface.repositories.crud_factory import CrudRepositoryFactory
from app.usecases.crud.crud_usecase import CrudUsecase
from pydantic import BaseModel


class SampleMongoItem(BaseModel):
    """Test-only MongoDB model proving MongoCRUDRepository parity."""

    table_name: ClassVar[str] = "sample_items"
    datasource: ClassVar[DatasourceType] = DatasourceType.MONGODB
    crud_exposed: ClassVar[bool] = True
    hidden_fields: ClassVar[frozenset[str]] = frozenset({"secret_note"})

    name: str
    category: str
    quantity: int
    active: bool = True
    secret_note: str = ""


def test_mongo_crud_repository_via_usecase() -> None:
    mongo_client = mongomock.MongoClient()
    mongo_db = mongo_client["test_db"]

    factory = CrudRepositoryFactory(
        models=[SampleMongoItem],
        postgres_session=None,
        mongo_database=mongo_db,
    )
    crud_usecase = CrudUsecase(repository_factory=factory)

    # Describe
    schema = crud_usecase.describe_datasource("sample-items")
    assert schema["name"] == "sample-mongo-item"
    field_names = {f["name"] for f in schema["fields"]}
    assert "secret_note" not in field_names
    assert {"name", "category", "quantity", "active"} <= field_names

    # Create
    created1 = crud_usecase.create(
        None,
        "sample-items",
        {"name": "Widget", "category": "tools", "quantity": 5, "secret_note": "hidden"},
    )
    crud_usecase.create(
        None,
        "sample-items",
        {"name": "Gadget", "category": "electronics", "quantity": 2},
    )
    created_id = created1.data["id"]
    assert "secret_note" not in created1.data

    # Retrieve detail
    detail = crud_usecase.retrieve(None, "sample-items", created_id)
    assert detail.data["name"] == "Widget"
    assert "secret_note" not in detail.data

    # List with filter and real total_data
    listed = crud_usecase.retrieve_list(
        None,
        "sample-items",
        page_number=1,
        page_size=10,
        filters={"category": "tools", "unknown_col": "ignored"},
    )
    assert listed.total_data == 1
    assert listed.total_page == 1
    assert len(listed.data) == 1
    assert listed.data[0]["name"] == "Widget"

    # Update + Delete
    updated = crud_usecase.update(None, "sample-items", created_id, {"quantity": 9})
    assert updated.data["quantity"] == 9
    crud_usecase.delete(None, "sample-items", created_id)

    with pytest.raises(EntityNotFoundError):
        crud_usecase.retrieve(None, "sample-items", created_id)

    with pytest.raises(CrudError, match="invalid object id"):
        crud_usecase.retrieve(None, "sample-items", "not-an-object-id")


def test_mongo_crud_sanitizes_hidden_system_and_operator_keys() -> None:
    mongo_client = mongomock.MongoClient()
    mongo_db = mongo_client["test_db"]

    factory = CrudRepositoryFactory(
        models=[SampleMongoItem],
        postgres_session=None,
        mongo_database=mongo_db,
    )
    crud_usecase = CrudUsecase(repository_factory=factory)

    created = crud_usecase.create(
        None,
        "sample-items",
        {
            "_id": "507f1f77bcf86cd799439011",
            "id": "507f1f77bcf86cd799439011",
            "name": "Sensor",
            "category": "iot",
            "quantity": 3,
            "secret_note": "must-not-persist",
            "$set": {"evil": 1},
            "unknown_field": "ignored",
        },
    )
    created_id = created.data["id"]
    assert created_id != "507f1f77bcf86cd799439011"

    raw_doc = mongo_db["sample_items"].find_one({"name": "Sensor"})
    assert raw_doc is not None
    assert "secret_note" not in raw_doc
    assert "$set" not in raw_doc
    assert "unknown_field" not in raw_doc

    crud_usecase.update(
        None,
        "sample-items",
        created_id,
        {
            "quantity": 10,
            "secret_note": "still-blocked",
            "$unset": {"name": ""},
            "unknown_field": "ignored",
        },
    )
    raw_updated = mongo_db["sample_items"].find_one({"_id": raw_doc["_id"]})
    assert raw_updated is not None
    assert raw_updated["quantity"] == 10
    assert raw_updated["name"] == "Sensor"
    assert "secret_note" not in raw_updated
    assert "$unset" not in raw_updated
    assert "unknown_field" not in raw_updated
