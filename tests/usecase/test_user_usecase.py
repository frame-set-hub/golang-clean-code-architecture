from datetime import UTC, datetime

import pytest
from app.domain.entities.user.request import (
    UserLoginRequest,
    UserRefreshTokenRequest,
    UserRegisterRequest,
)
from app.domain.entities.user.user import UserEntity
from app.domain.exceptions import (
    DuplicateEmailError,
    InvalidCredentialsError,
    InvalidEmailError,
    TokenError,
)
from app.domain.models.user import UserModel, UserPermissionModel, UserTokenModel
from app.domain.repositories.user import IUserRepository
from app.shared.authentication.jwt import BcryptPasswordHasher, JWTService
from app.usecases.user.user_usecase import UserUsecase


class InMemoryUserRepository(IUserRepository):
    """Fake in-memory user repository for isolated usecase tests."""

    def __init__(self) -> None:
        self._users: dict[int, UserModel] = {}
        self._tokens: dict[int, UserTokenModel] = {}
        self._permissions: dict[int, UserPermissionModel] = {}
        self._next_id = 1

    def get_user_by_email(self, email: str) -> UserModel | None:
        return next((u for u in self._users.values() if u.email == email), None)

    def get_user_by_id(self, user_id: int) -> UserModel | None:
        return self._users.get(user_id)

    def insert_user(self, request: UserRegisterRequest) -> UserEntity:
        if self.get_user_by_email(request.email) is not None:
            raise DuplicateEmailError("email already exists")
        now = datetime.now(UTC)
        user_id = self._next_id
        self._next_id += 1
        model = UserModel(
            id=user_id,
            email=request.email,
            first_name=request.first_name,
            last_name=request.last_name,
            password=request.password,
            created_at=now,
            updated_at=now,
        )
        self._users[user_id] = model
        return model.to_entity()

    def upsert_oauth(self, user_id: int, access_token: str, refresh_token: str) -> None:
        user = self._users.get(user_id)
        existing = self._tokens.get(user_id)
        now = datetime.now(UTC)
        if existing is not None:
            existing.access = access_token
            existing.refresh = refresh_token
            existing.updated_at = now
        else:
            self._tokens[user_id] = UserTokenModel(
                id=len(self._tokens) + 1,
                user_id=user_id,
                user=user,
                access=access_token,
                refresh=refresh_token,
                updated_at=now,
            )

    def find_one_oauth_by_user_id(self, user_id: int) -> UserTokenModel | None:
        return self._tokens.get(user_id)

    def find_oauth_by_user_id_and_access_token(
        self,
        user_id: int,
        access_token: str,
    ) -> UserTokenModel | None:
        token = self._tokens.get(user_id)
        if token is not None and token.access == access_token:
            return token
        return None

    def delete_oauth_by_user_id(self, user_id: int) -> None:
        self._tokens.pop(user_id, None)

    def get_user_permission_by_user_id(self, user_id: int) -> UserPermissionModel | None:
        return self._permissions.get(user_id)


def _make_usecase() -> tuple[UserUsecase, InMemoryUserRepository, JWTService]:
    repo = InMemoryUserRepository()
    jwt_service = JWTService(
        secret_key="test-usecase-secret-key-32-bytes!!",
        app_name="Test App",
        access_expires=600,
        refresh_expires=3600,
    )
    hasher = BcryptPasswordHasher(rounds=10)
    return UserUsecase(repo, jwt_service, hasher), repo, jwt_service


def test_register_and_login_flow() -> None:
    usecase, repo, _ = _make_usecase()

    user = usecase.register_user(
        UserRegisterRequest(
            email="alice@example.com",
            password="password123",
            first_name="Alice",
            last_name="Dev",
        )
    )
    assert user.id == 1
    assert user.email == "alice@example.com"
    stored = repo.get_user_by_id(1)
    assert stored is not None
    assert stored.password != "password123"

    with pytest.raises(InvalidEmailError, match="email pattern is invalid"):
        usecase.register_user(
            UserRegisterRequest(
                email="invalid-email",
                password="pw",
                first_name="A",
                last_name="B",
            )
        )

    with pytest.raises(DuplicateEmailError):
        usecase.register_user(
            UserRegisterRequest(
                email="alice@example.com",
                password="pw",
                first_name="A",
                last_name="B",
            )
        )

    with pytest.raises(InvalidCredentialsError, match="password is invalid"):
        usecase.user_login(UserLoginRequest(email="alice@example.com", password="wrong"))

    with pytest.raises(InvalidCredentialsError, match="user not found"):
        usecase.user_login(UserLoginRequest(email="nobody@example.com", password="wrong"))

    login_res = usecase.user_login(
        UserLoginRequest(email="alice@example.com", password="password123")
    )
    assert login_res.user.email == "alice@example.com"
    assert login_res.token.access != login_res.token.refresh


def test_refresh_keeps_exp_and_auth_rejects_refresh_token() -> None:
    usecase, _, jwt_service = _make_usecase()
    usecase.register_user(
        UserRegisterRequest(
            email="bob@example.com",
            password="password123",
            first_name="Bob",
            last_name="Builder",
        )
    )
    login_res = usecase.user_login(
        UserLoginRequest(email="bob@example.com", password="password123")
    )

    orig_refresh_payload = jwt_service.parse_token(
        login_res.token.refresh,
        expected_sub="refresh-token",
    )

    # Auth must reject a refresh token passed as Bearer token
    with pytest.raises(TokenError, match="token type is invalid"):
        usecase.user_authentication(login_res.token.refresh)

    # Valid access token authenticates cleanly
    authed_user, perm = usecase.user_authentication(login_res.token.access)
    assert authed_user.email == "bob@example.com"
    assert perm is None

    # Refresh issues updated access & refresh while preserving original refresh exp
    refreshed = usecase.user_refresh_token(
        UserRefreshTokenRequest(refresh_token=login_res.token.refresh)
    )
    new_refresh_payload = jwt_service.parse_token(
        refreshed.token.refresh,
        expected_sub="refresh-token",
    )
    assert new_refresh_payload.exp == orig_refresh_payload.exp
    assert refreshed.token.access
    assert refreshed.token.refresh

    # Logout deletes stored token row and invalidates both access and refresh
    usecase.user_logout(UserRefreshTokenRequest(refresh_token=refreshed.token.refresh))
    with pytest.raises(TokenError, match="user token not found"):
        usecase.user_authentication(refreshed.token.access)
    with pytest.raises(TokenError, match="user token not found"):
        usecase.user_logout(UserRefreshTokenRequest(refresh_token=refreshed.token.refresh))
