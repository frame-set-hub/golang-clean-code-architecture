from abc import ABC, abstractmethod

from app.domain.entities.user.request import (
    UserLoginRequest,
    UserRefreshTokenRequest,
    UserRegisterRequest,
)
from app.domain.entities.user.response import UserLoginResponse
from app.domain.entities.user.user import UserEntity, UserTokenClaims, UserTokenEntity
from app.domain.exceptions import InvalidCredentialsError, InvalidEmailError, TokenError
from app.domain.models.user import UserPermissionModel
from app.domain.repositories.auth import IPasswordHasher, ITokenService
from app.domain.repositories.user import IUserRepository


class IUserUsecase(ABC):
    """Port defining application use cases for user management and auth."""

    @abstractmethod
    def register_user(self, request: UserRegisterRequest) -> UserEntity:
        """Validate email, hash password, and register a new user."""

    @abstractmethod
    def user_login(self, request: UserLoginRequest) -> UserLoginResponse:
        """Authenticate credentials and issue/store access and refresh tokens."""

    @abstractmethod
    def user_logout(self, request: UserRefreshTokenRequest) -> None:
        """Validate refresh token and revoke the active token session."""

    @abstractmethod
    def user_refresh_token(self, request: UserRefreshTokenRequest) -> UserLoginResponse:
        """Issue a new access token while preserving refresh token expiration."""

    @abstractmethod
    def user_authentication(self, token: str) -> tuple[UserEntity, UserPermissionModel | None]:
        """Validate an access token against JWT claims and persisted token state."""

    @abstractmethod
    def get_user_profile(self, user_id: int) -> UserEntity:
        """Fetch a user's public profile by id."""


class UserUsecase(IUserUsecase):
    """Concrete implementation of user authentication and profile use cases."""

    def __init__(
        self,
        user_repository: IUserRepository,
        token_service: ITokenService,
        password_hasher: IPasswordHasher,
    ) -> None:
        self._user_repository = user_repository
        self._token_service = token_service
        self._password_hasher = password_hasher

    def register_user(self, request: UserRegisterRequest) -> UserEntity:
        if not request.is_email():
            raise InvalidEmailError("email pattern is invalid")

        hashed_password = self._password_hasher.hash_password(request.password)
        hashed_request = request.model_copy(update={"password": hashed_password})
        return self._user_repository.insert_user(hashed_request)

    def user_login(self, request: UserLoginRequest) -> UserLoginResponse:
        user_model = self._user_repository.get_user_by_email(request.email)
        if user_model is None:
            raise InvalidCredentialsError("user not found")

        if not self._password_hasher.verify_password(request.password, user_model.password):
            raise InvalidCredentialsError("password is invalid")

        claims = UserTokenClaims(id=user_model.id)
        access_token = self._token_service.create_access_token(claims)
        refresh_token = self._token_service.create_refresh_token(claims)

        self._user_repository.upsert_oauth(user_model.id, access_token, refresh_token)

        return UserLoginResponse(
            user=user_model.to_entity(),
            token=UserTokenEntity(access=access_token, refresh=refresh_token),
        )

    def user_refresh_token(self, request: UserRefreshTokenRequest) -> UserLoginResponse:
        payload = self._token_service.parse_token(
            request.refresh_token,
            expected_sub="refresh-token",
        )
        user_id = payload.claims.id

        token_row = self._user_repository.find_one_oauth_by_user_id(user_id)
        if token_row is None or token_row.refresh != request.refresh_token:
            raise TokenError("user token not found")

        user_model = token_row.user or self._user_repository.get_user_by_id(user_id)
        if user_model is None:
            raise TokenError("user token not found")

        claims = UserTokenClaims(id=user_id)
        new_access = self._token_service.create_access_token(claims)
        new_refresh = self._token_service.create_refresh_token(
            claims,
            expires_at=payload.exp,
        )

        self._user_repository.upsert_oauth(user_id, new_access, new_refresh)

        return UserLoginResponse(
            user=user_model.to_entity(),
            token=UserTokenEntity(access=new_access, refresh=new_refresh),
        )

    def user_logout(self, request: UserRefreshTokenRequest) -> None:
        payload = self._token_service.parse_token(
            request.refresh_token,
            expected_sub="refresh-token",
        )
        user_id = payload.claims.id

        token_row = self._user_repository.find_one_oauth_by_user_id(user_id)
        if token_row is None or token_row.refresh != request.refresh_token:
            raise TokenError("user token not found")

        self._user_repository.delete_oauth_by_user_id(user_id)

    def user_authentication(self, token: str) -> tuple[UserEntity, UserPermissionModel | None]:
        if not token:
            raise TokenError("token format is invalid")

        payload = self._token_service.parse_token(token, expected_sub="access-token")
        user_id = payload.claims.id

        token_row = self._user_repository.find_oauth_by_user_id_and_access_token(user_id, token)
        if token_row is None:
            raise TokenError("user token not found")

        user_model = token_row.user or self._user_repository.get_user_by_id(user_id)
        if user_model is None:
            raise TokenError("user token not found")

        user_permission = self._user_repository.get_user_permission_by_user_id(user_id)
        return user_model.to_entity(), user_permission

    def get_user_profile(self, user_id: int) -> UserEntity:
        user_model = self._user_repository.get_user_by_id(user_id)
        if user_model is None:
            raise InvalidCredentialsError("user not found")
        return user_model.to_entity()
