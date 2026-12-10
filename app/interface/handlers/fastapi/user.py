from fastapi import APIRouter, Depends, status

from app.domain.entities.user.request import (
    UserLoginRequest,
    UserRefreshTokenRequest,
    UserRegisterRequest,
)
from app.domain.entities.user.response import UserLoginResponse
from app.domain.entities.user.user import UserEntity
from app.domain.exceptions import (
    DomainError,
    DuplicateEmailError,
    InvalidCredentialsError,
    InvalidEmailError,
    InvalidPasswordError,
)
from app.interface.handlers.fastapi.dependencies import (
    AuthContext,
    get_current_user,
    get_user_usecase,
)
from app.interface.handlers.fastapi.response import (
    LOGIN_USER_ERROR,
    LOGOUT_USER_ERROR,
    REFRESH_TOKEN_ERROR,
    REGISTER_USER_ERROR,
    APIErrorHTTPError,
    ErrorResponse,
)
from app.usecases.user.user_usecase import IUserUsecase

router = APIRouter(prefix="/users", tags=["User"])


@router.post(
    "/register",
    response_model=UserEntity,
    status_code=status.HTTP_201_CREATED,
    responses={400: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
)
def register_user(
    payload: UserRegisterRequest,
    user_usecase: IUserUsecase = Depends(get_user_usecase),
) -> UserEntity:
    """Register a new user account."""
    try:
        return user_usecase.register_user(payload)
    except (InvalidEmailError, InvalidPasswordError) as exc:
        raise APIErrorHTTPError(
            status.HTTP_400_BAD_REQUEST,
            REGISTER_USER_ERROR,
            str(exc),
        ) from exc
    except DuplicateEmailError as exc:
        raise APIErrorHTTPError(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            REGISTER_USER_ERROR,
            str(exc),
        ) from exc
    except DomainError as exc:
        raise APIErrorHTTPError(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            REGISTER_USER_ERROR,
            str(exc),
        ) from exc


@router.post(
    "/login",
    response_model=UserLoginResponse,
    status_code=status.HTTP_200_OK,
    responses={400: {"model": ErrorResponse}},
)
def user_login(
    payload: UserLoginRequest,
    user_usecase: IUserUsecase = Depends(get_user_usecase),
) -> UserLoginResponse:
    """Authenticate a user and issue access and refresh tokens."""
    try:
        return user_usecase.user_login(payload)
    except (InvalidCredentialsError, DomainError) as exc:
        raise APIErrorHTTPError(
            status.HTTP_400_BAD_REQUEST,
            LOGIN_USER_ERROR,
            str(exc),
        ) from exc


@router.post(
    "/logout",
    status_code=status.HTTP_200_OK,
    responses={400: {"model": ErrorResponse}},
)
def user_logout(
    payload: UserRefreshTokenRequest,
    user_usecase: IUserUsecase = Depends(get_user_usecase),
) -> None:
    """Revoke active tokens for the refresh token owner."""
    try:
        user_usecase.user_logout(payload)
    except DomainError as exc:
        raise APIErrorHTTPError(
            status.HTTP_400_BAD_REQUEST,
            LOGOUT_USER_ERROR,
            str(exc),
        ) from exc
    return None


@router.post(
    "/refresh-token",
    response_model=UserLoginResponse,
    status_code=status.HTTP_200_OK,
    responses={400: {"model": ErrorResponse}},
)
def refresh_token(
    payload: UserRefreshTokenRequest,
    user_usecase: IUserUsecase = Depends(get_user_usecase),
) -> UserLoginResponse:
    """Issue a new access token while preserving the refresh token expiry."""
    try:
        return user_usecase.user_refresh_token(payload)
    except DomainError as exc:
        raise APIErrorHTTPError(
            status.HTTP_400_BAD_REQUEST,
            REFRESH_TOKEN_ERROR,
            str(exc),
        ) from exc


@router.post(
    "/profile",
    response_model=UserEntity,
    status_code=status.HTTP_200_OK,
    responses={401: {"model": ErrorResponse}},
)
def get_user_profile_post(
    auth: AuthContext = Depends(get_current_user),
) -> UserEntity:
    """Get authenticated user's profile (Go parity POST endpoint)."""
    return auth.user


@router.get(
    "/profile",
    response_model=UserEntity,
    status_code=status.HTTP_200_OK,
    responses={401: {"model": ErrorResponse}},
)
def get_user_profile_get(
    auth: AuthContext = Depends(get_current_user),
) -> UserEntity:
    """Get authenticated user's profile (REST convenience GET endpoint)."""
    return auth.user
