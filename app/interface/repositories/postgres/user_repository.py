from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.domain.entities.user.request import UserRegisterRequest
from app.domain.entities.user.user import UserEntity
from app.domain.exceptions import DuplicateEmailError
from app.domain.models.user import UserModel, UserPermissionModel, UserTokenModel
from app.domain.repositories.user import IUserRepository


class PostgresUserRepository(IUserRepository):
    """SQLAlchemy implementation of IUserRepository."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_user_by_email(self, email: str) -> UserModel | None:
        stmt = select(UserModel).where(UserModel.email == email)
        return self._session.scalar(stmt)

    def get_user_by_id(self, user_id: int) -> UserModel | None:
        stmt = select(UserModel).where(UserModel.id == user_id)
        return self._session.scalar(stmt)

    def insert_user(self, request: UserRegisterRequest) -> UserEntity:
        user_model = UserModel(
            email=request.email,
            first_name=request.first_name,
            last_name=request.last_name,
            password=request.password,
        )
        self._session.add(user_model)
        try:
            self._session.commit()
        except IntegrityError as exc:
            self._session.rollback()
            raise DuplicateEmailError("email already exists") from exc
        self._session.refresh(user_model)
        return user_model.to_entity()

    def upsert_oauth(self, user_id: int, access_token: str, refresh_token: str) -> None:
        now = datetime.now(UTC)
        existing = self._session.scalar(
            select(UserTokenModel).where(UserTokenModel.user_id == user_id)
        )
        if existing is not None:
            existing.access = access_token
            existing.refresh = refresh_token
            existing.updated_at = now
            self._session.commit()
            return

        self._session.add(
            UserTokenModel(
                user_id=user_id,
                access=access_token,
                refresh=refresh_token,
            )
        )
        try:
            self._session.commit()
        except IntegrityError:
            self._session.rollback()
            existing = self._session.scalar(
                select(UserTokenModel).where(UserTokenModel.user_id == user_id)
            )
            if existing is None:
                raise
            existing.access = access_token
            existing.refresh = refresh_token
            existing.updated_at = now
            self._session.commit()

    def find_one_oauth_by_user_id(self, user_id: int) -> UserTokenModel | None:
        stmt = (
            select(UserTokenModel)
            .options(joinedload(UserTokenModel.user))
            .where(UserTokenModel.user_id == user_id)
        )
        return self._session.scalar(stmt)

    def find_oauth_by_user_id_and_access_token(
        self,
        user_id: int,
        access_token: str,
    ) -> UserTokenModel | None:
        stmt = (
            select(UserTokenModel)
            .options(joinedload(UserTokenModel.user))
            .where(
                UserTokenModel.user_id == user_id,
                UserTokenModel.access == access_token,
            )
        )
        return self._session.scalar(stmt)

    def delete_oauth_by_user_id(self, user_id: int) -> None:
        stmt = delete(UserTokenModel).where(UserTokenModel.user_id == user_id)
        self._session.execute(stmt)
        self._session.commit()

    def get_user_permission_by_user_id(self, user_id: int) -> UserPermissionModel | None:
        stmt = select(UserPermissionModel).where(UserPermissionModel.user_id == user_id)
        return self._session.scalar(stmt)
