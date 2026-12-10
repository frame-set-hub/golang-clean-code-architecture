import logging
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, FastAPI, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from pymongo.database import Database
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config.settings import Settings
from app.domain.repositories.auth import IPasswordHasher, ITokenService
from app.infrastructure.database.mongodb.connector import MongoConnector
from app.infrastructure.database.postgres.connector import PostgresConnector
from app.interface.handlers.fastapi.crud import router as crud_router
from app.interface.handlers.fastapi.monitor import router as monitor_router
from app.interface.handlers.fastapi.response import (
    CRUD_ERROR,
    LOGIN_USER_ERROR,
    LOGOUT_USER_ERROR,
    REFRESH_TOKEN_ERROR,
    REGISTER_USER_ERROR,
    ROUTER_CHECK_ERROR,
    APIErrorHTTPError,
    error_response,
)
from app.interface.handlers.fastapi.user import router as user_router
from app.shared.authentication.jwt import BcryptPasswordHasher, JWTService

access_logger = logging.getLogger("app.access")
logger = logging.getLogger(__name__)


@dataclass(slots=True)
class AppContainer:
    """Dependency injection container built by create_app()."""

    settings: Settings
    postgres_connector: PostgresConnector
    mongo_connector: MongoConnector
    token_service: ITokenService
    password_hasher: IPasswordHasher

    def get_db_session(self) -> Iterator[Session]:
        """Yield a request-scoped SQLAlchemy session."""
        yield from self.postgres_connector.get_session()

    def get_mongo_database(self) -> Database[dict[str, Any]]:
        """Return the configured MongoDB database lazily."""
        return self.mongo_connector.get_database()

    def close(self) -> None:
        """Dispose database connections on shutdown."""
        self.postgres_connector.close()
        self.mongo_connector.close()


def _validation_trace_id(path: str) -> str:
    if path.endswith("/users/register"):
        return REGISTER_USER_ERROR
    if path.endswith("/users/login"):
        return LOGIN_USER_ERROR
    if path.endswith("/users/refresh-token"):
        return REFRESH_TOKEN_ERROR
    if path.endswith("/users/logout"):
        return LOGOUT_USER_ERROR
    return CRUD_ERROR


def _format_validation_error(exc: RequestValidationError) -> str:
    parts: list[str] = []
    for err in exc.errors():
        loc = ".".join(str(item) for item in err.get("loc", ()))
        msg = err.get("msg", "validation error")
        parts.append(f"{loc}: {msg}" if loc else str(msg))
    return "; ".join(parts) if parts else "validation error"


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build and configure the FastAPI application with lazy DB connectors."""
    resolved_settings = settings or Settings()

    container = AppContainer(
        settings=resolved_settings,
        postgres_connector=PostgresConnector(resolved_settings.sqlalchemy_database_url),
        mongo_connector=MongoConnector(
            uri=resolved_settings.APP_MONGODB_DB_ATLAS_URI,
            db_name=resolved_settings.APP_MONGODB_DB_NAME,
        ),
        token_service=JWTService(
            secret_key=resolved_settings.APP_SECRET_KEY,
            app_name=resolved_settings.APP_NAME,
            access_expires=resolved_settings.APP_JWT_ACCESS_EXPIRES,
            refresh_expires=resolved_settings.APP_JWT_REFRESH_EXPIRES,
        ),
        password_hasher=BcryptPasswordHasher(rounds=10),
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            container.close()

    fastapi_app = FastAPI(
        title=resolved_settings.APP_NAME,
        version=resolved_settings.APP_VERSION,
        description="Python (FastAPI) Clean Architecture rewrite of golang-clean-code-architecture",
        lifespan=lifespan,
    )
    fastapi_app.state.container = container

    @fastapi_app.middleware("http")
    async def access_log_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        response = await call_next(request)
        timestamp = datetime.now(UTC).strftime("%Y/%m/%d/ %H:%M:%S")
        client_ip = request.client.host if request.client else "-"
        access_logger.info(
            "%s [%s] %s - %s %s",
            timestamp,
            client_ip,
            response.status_code,
            request.method,
            request.url.path,
        )
        return response

    fastapi_app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["GET", "POST", "HEAD", "PUT", "DELETE", "PATCH"],
        allow_headers=["*"],
        allow_credentials=False,
    )

    @fastapi_app.exception_handler(APIErrorHTTPError)
    async def api_error_exception_handler(
        _request: Request,
        exc: APIErrorHTTPError,
    ) -> Response:
        return error_response(exc.status_code, exc.trace_id, exc.message)

    @fastapi_app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request,
        exc: RequestValidationError,
    ) -> Response:
        trace_id = _validation_trace_id(request.url.path)
        message = _format_validation_error(exc)
        return error_response(status.HTTP_400_BAD_REQUEST, trace_id, message)

    @fastapi_app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        _request: Request,
        exc: StarletteHTTPException,
    ) -> Response:
        if exc.status_code == status.HTTP_404_NOT_FOUND:
            return error_response(
                status.HTTP_404_NOT_FOUND,
                ROUTER_CHECK_ERROR,
                "rotuer not found",
            )
        return error_response(exc.status_code, CRUD_ERROR, str(exc.detail))

    @fastapi_app.exception_handler(Exception)
    async def unhandled_exception_handler(
        _request: Request,
        exc: Exception,
    ) -> Response:
        logger.exception("Unhandled server error", exc_info=exc)
        return error_response(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            CRUD_ERROR,
            "internal server error",
        )

    api_v1 = APIRouter(prefix="/api/v1")
    api_v1.include_router(monitor_router)
    api_v1.include_router(user_router)
    api_v1.include_router(crud_router)
    fastapi_app.include_router(api_v1)

    return fastapi_app


app = create_app()
