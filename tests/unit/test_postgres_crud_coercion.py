from datetime import UTC, date, datetime
from typing import ClassVar
from unittest.mock import MagicMock

import pytest
from app.domain.entities.crud.models import DatasourceType
from app.domain.exceptions import CrudError
from app.domain.models.base import Base
from app.domain.models.user import UserModel
from app.infrastructure.database.postgres.connector import PostgresConnector
from app.interface.repositories.postgres.crud_repository import PostgresCRUDRepository
from sqlalchemy import JSON, Date, DateTime, Integer, String
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Mapped, mapped_column


class CoercionSampleModel(Base):
    __tablename__ = "coercion_samples"

    table_name: ClassVar[str] = "coercion_samples"
    datasource: ClassVar[DatasourceType] = DatasourceType.POSTGRESQL
    crud_exposed: ClassVar[bool] = True
    hidden_fields: ClassVar[frozenset[str]] = frozenset()

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    birth_date: Mapped[date] = mapped_column(Date, nullable=False)
    meta: Mapped[dict] = mapped_column(JSON, nullable=False)


class WriteFilterSampleModel(Base):
    __tablename__ = "write_filter_samples"

    table_name: ClassVar[str] = "write_filter_samples"
    datasource: ClassVar[DatasourceType] = DatasourceType.POSTGRESQL
    crud_exposed: ClassVar[bool] = True
    hidden_fields: ClassVar[frozenset[str]] = frozenset({"secret_note"})

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    secret_note: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )


def test_coerce_datetime_date_and_unsupported_types() -> None:
    connector = PostgresConnector("sqlite+pysqlite:///:memory:")
    session = connector.create_session()
    try:
        user_repo = PostgresCRUDRepository(session=session, model_cls=UserModel)
        created_at_col = UserModel.__table__.c.created_at

        parsed_dt = user_repo._coerce_column_value(created_at_col, "2026-01-02T03:04:05Z")
        assert parsed_dt == datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)

        with pytest.raises(CrudError, match="invalid datetime value for created_at"):
            user_repo._coerce_column_value(created_at_col, "zzz")

        sample_repo = PostgresCRUDRepository(session=session, model_cls=CoercionSampleModel)
        birth_date_col = CoercionSampleModel.__table__.c.birth_date
        meta_col = CoercionSampleModel.__table__.c.meta

        assert sample_repo._coerce_column_value(birth_date_col, "2026-05-01") == date(2026, 5, 1)
        with pytest.raises(CrudError, match="invalid date value for birth_date"):
            sample_repo._coerce_column_value(birth_date_col, "not-a-date")

        with pytest.raises(CrudError, match="unsupported filter type for meta"):
            sample_repo._coerce_column_value(meta_col, '{"a": 1}')
    finally:
        session.close()
        connector.close()


def test_sqlalchemy_error_triggers_rollback_and_clean_crud_error() -> None:
    mock_session = MagicMock()
    mock_session.scalar.side_effect = OperationalError(
        "SELECT * FROM users",
        {},
        Exception("raw db detail"),
    )

    repo = PostgresCRUDRepository(session=mock_session, model_cls=UserModel)

    with pytest.raises(CrudError, match="^invalid query$"):
        repo.get_list(page_number=1, page_size=10, filters={"email": "a@b.com"})

    mock_session.rollback.assert_called_once()


def test_postgres_crud_write_filters_hidden_and_system_fields() -> None:
    connector = PostgresConnector("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(
        bind=connector.engine,
        tables=[UserModel.__table__, WriteFilterSampleModel.__table__],
    )
    session = connector.create_session()
    try:
        sample_repo = PostgresCRUDRepository(session=session, model_cls=WriteFilterSampleModel)
        sentinel_created_at = datetime(2000, 1, 1, tzinfo=UTC)

        created = sample_repo.create(
            {
                "id": 999,
                "name": "Widget",
                "secret_note": "leaked-on-create",
                "created_at": sentinel_created_at,
                "unknown_field": "ignored",
            }
        )
        assert created.data["id"] == 1
        assert created.data["name"] == "Widget"
        assert "secret_note" not in created.data

        stored_sample = session.get(WriteFilterSampleModel, 1)
        assert stored_sample is not None
        assert stored_sample.secret_note is None
        assert stored_sample.created_at.replace(tzinfo=UTC) != sentinel_created_at

        updated = sample_repo.update(
            "1",
            {
                "id": 888,
                "name": "Widget v2",
                "secret_note": "leaked-on-update",
                "unknown_field": "ignored",
            },
        )
        assert updated.data["id"] == 1
        assert updated.data["name"] == "Widget v2"
        session.refresh(stored_sample)
        assert stored_sample.secret_note is None

        # Also verify UserModel.update cannot overwrite password or id
        user = UserModel(
            email="safe@example.com",
            first_name="Safe",
            last_name="User",
            password="hashed-password-original",
        )
        session.add(user)
        session.commit()
        session.refresh(user)

        user_repo = PostgresCRUDRepository(session=session, model_cls=UserModel)
        updated_user = user_repo.update(
            str(user.id),
            {
                "id": 777,
                "first_name": "Updated",
                "password": "attacker-password",
                "unknown": "ignored",
            },
        )
        assert updated_user.data["id"] == user.id
        assert updated_user.data["first_name"] == "Updated"
        assert "password" not in updated_user.data
        session.refresh(user)
        assert user.password == "hashed-password-original"
    finally:
        session.close()
        connector.close()
