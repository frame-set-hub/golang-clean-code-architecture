from datetime import UTC, datetime
from typing import ClassVar

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.domain.entities.crud.models import DatasourceType
from app.domain.entities.user.user import UserEntity
from app.domain.models.base import Base


def _utc_now() -> datetime:
    return datetime.now(UTC)


class UserModel(Base):
    """SQLAlchemy model for the users table."""

    __tablename__ = "users"

    table_name: ClassVar[str] = "users"
    datasource: ClassVar[DatasourceType] = DatasourceType.POSTGRESQL
    crud_exposed: ClassVar[bool] = True
    hidden_fields: ClassVar[frozenset[str]] = frozenset({"password"})

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    first_name: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    last_name: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    password: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        default=_utc_now,
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        default=_utc_now,
        onupdate=_utc_now,
        nullable=False,
    )

    def to_entity(self) -> UserEntity:
        """Convert ORM row into a safe public UserEntity (never exposes password)."""
        return UserEntity.model_validate(self)


class UserTokenModel(Base):
    """SQLAlchemy model for active user access/refresh tokens."""

    __tablename__ = "user_tokens"

    table_name: ClassVar[str] = "user_tokens"
    datasource: ClassVar[DatasourceType] = DatasourceType.POSTGRESQL
    crud_exposed: ClassVar[bool] = False
    hidden_fields: ClassVar[frozenset[str]] = frozenset({"access", "refresh"})

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("users.id", onupdate="CASCADE", ondelete="SET NULL"),
        unique=True,
        index=True,
        nullable=True,
    )
    user: Mapped[UserModel | None] = relationship("UserModel")
    access: Mapped[str] = mapped_column(Text, nullable=False)
    refresh: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        default=_utc_now,
        onupdate=_utc_now,
        nullable=False,
    )


class UserPermissionModel(Base):
    """SQLAlchemy model for user authorization permissions."""

    __tablename__ = "user_permissions"

    table_name: ClassVar[str] = "user_permissions"
    datasource: ClassVar[DatasourceType] = DatasourceType.POSTGRESQL
    crud_exposed: ClassVar[bool] = True
    hidden_fields: ClassVar[frozenset[str]] = frozenset()

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("users.id", onupdate="CASCADE", ondelete="SET NULL"),
        unique=True,
        index=True,
        nullable=True,
    )
    user: Mapped[UserModel | None] = relationship("UserModel")
    permission: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        default=_utc_now,
        onupdate=_utc_now,
        nullable=False,
    )
