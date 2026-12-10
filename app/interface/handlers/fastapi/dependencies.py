from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any, Protocol

from fastapi import Depends, Request, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pymongo.database import Database
from sqlalchemy.orm import Session

from app.config.crud_models import CRUD_MODELS
from app.config.settings import Settings
from app.domain.entities.user.user import UserEntity
from app.domain.exceptions import TokenError
from app.domain.models.user import UserPermissionModel
from app.domain.repositories.auth import IPasswordHasher, ITokenService
from app.interface.handlers.fastapi.response import AuthenticationHTTPError
from app.interface.repositories.crud_factory import CrudRepositoryFactory
from app.interface.repositories.postgres.user_repository import PostgresUserRepository
from app.usecases.crud.crud_usecase import CrudUsecase, ICRUDUsecase
from app.usecases.user.user_usecase import IUserUsecase, UserUsecase

_bearer_scheme = HTTPBearer(auto_error=False)


class IAppContainer(Protocol):
    """Protocol describing the application dependency container stored on app.state."""

    settings: Settings
    token_service: ITokenService
    password_hasher: IPasswordHasher

    def get_db_session(self) -> Iterator[Session]: ...

    def get_mongo_database(self) -> Database[dict[str, Any]]: ...


@dataclass(slots=True)
class AuthContext:
    """Authenticated user and optional permission attached by the JWT dependency."""

    user: UserEntity
    permission: UserPermissionModel | None


def get_container(request: Request) -> IAppContainer:
    """Retrieve the application container attached during create_app()."""
    return request.app.state.container


def get_settings(container: IAppContainer = Depends(get_container)) -> Settings:
    """Provide application Settings instance."""
    return container.settings


def get_db_session(container: IAppContainer = Depends(get_container)) -> Iterator[Session]:
    """Yield a request-scoped SQLAlchemy session."""
    yield from container.get_db_session()


def get_user_usecase(
    container: IAppContainer = Depends(get_container),
    session: Session = Depends(get_db_session),
) -> IUserUsecase:
    """Construct UserUsecase with request-scoped PostgreSQL repository."""
    user_repo = PostgresUserRepository(session=session)
    return UserUsecase(
        user_repository=user_repo,
        token_service=container.token_service,
        password_hasher=container.password_hasher,
    )


def get_crud_usecase(
    container: IAppContainer = Depends(get_container),
    session: Session = Depends(get_db_session),
) -> ICRUDUsecase:
    """Construct CrudUsecase with request-scoped repository factory."""
    factory = CrudRepositoryFactory(
        models=CRUD_MODELS,
        postgres_session=session,
        mongo_database=container.get_mongo_database,
    )
    return CrudUsecase(repository_factory=factory)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Security(_bearer_scheme),
    user_usecase: IUserUsecase = Depends(get_user_usecase),
) -> AuthContext:
    """Validate Bearer access JWT and load user + permission."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthenticationHTTPError("token format is invalid")

    try:
        user_entity, permission = user_usecase.user_authentication(credentials.credentials)
    except TokenError as exc:
        raise AuthenticationHTTPError(str(exc)) from exc

    return AuthContext(user=user_entity, permission=permission)
