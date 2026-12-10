from typing import Any

from fastapi import APIRouter, Depends, Request, status

from app.domain.entities.crud.response import DataListResponse, DataResponse
from app.domain.exceptions import DomainError
from app.interface.handlers.fastapi.dependencies import (
    AuthContext,
    get_crud_usecase,
    get_current_user,
)
from app.interface.handlers.fastapi.response import (
    CRUD_ERROR,
    APIErrorHTTPError,
    ErrorResponse,
)
from app.usecases.crud.crud_usecase import ICRUDUsecase

router = APIRouter(prefix="/data", tags=["CRUD"])


def _parse_int_query(raw: str | None, default: int) -> int:
    if raw is None:
        return default
    return int(raw)


@router.get(
    "/{entity_model_slug}/describe",
    response_model=dict[str, Any],
    status_code=status.HTTP_200_OK,
    responses={400: {"model": ErrorResponse}, 401: {"model": ErrorResponse}},
)
def describe_model(
    entity_model_slug: str,
    _auth: AuthContext = Depends(get_current_user),
    crud_usecase: ICRUDUsecase = Depends(get_crud_usecase),
) -> dict[str, Any]:
    """Return Avro-like schema metadata for an exposed CRUD model."""
    try:
        return crud_usecase.describe_datasource(entity_model_slug.strip(), "detail")
    except DomainError as exc:
        raise APIErrorHTTPError(status.HTTP_400_BAD_REQUEST, CRUD_ERROR, str(exc)) from exc


@router.get(
    "/{entity_model_slug}/",
    response_model=DataListResponse,
    status_code=status.HTTP_200_OK,
    responses={400: {"model": ErrorResponse}, 401: {"model": ErrorResponse}},
)
@router.get(
    "/{entity_model_slug}",
    response_model=DataListResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def retrieve_list(
    entity_model_slug: str,
    request: Request,
    auth: AuthContext = Depends(get_current_user),
    crud_usecase: ICRUDUsecase = Depends(get_crud_usecase),
) -> DataListResponse:
    """List records for an exposed CRUD model with pagination and equality filters."""
    query_params = dict(request.query_params)
    try:
        page = _parse_int_query(query_params.pop("_page", None), default=1)
        page_size = _parse_int_query(query_params.pop("_pageSize", None), default=10)
    except ValueError as exc:
        raise APIErrorHTTPError(
            status.HTTP_400_BAD_REQUEST,
            CRUD_ERROR,
            "invalid pagination query parameter",
        ) from exc

    try:
        return crud_usecase.retrieve_list(
            user_permission=auth.permission,
            entity_model_slug=entity_model_slug.strip(),
            page_number=page,
            page_size=page_size,
            filters=query_params or None,
        )
    except DomainError as exc:
        raise APIErrorHTTPError(status.HTTP_400_BAD_REQUEST, CRUD_ERROR, str(exc)) from exc


@router.get(
    "/{entity_model_slug}/{entity_id}",
    response_model=DataResponse,
    status_code=status.HTTP_200_OK,
    responses={400: {"model": ErrorResponse}, 401: {"model": ErrorResponse}},
)
def retrieve_detail(
    entity_model_slug: str,
    entity_id: str,
    auth: AuthContext = Depends(get_current_user),
    crud_usecase: ICRUDUsecase = Depends(get_crud_usecase),
) -> DataResponse:
    """Fetch a single record by primary key for an exposed CRUD model."""
    try:
        return crud_usecase.retrieve(
            user_permission=auth.permission,
            entity_model_slug=entity_model_slug.strip(),
            entity_id=entity_id,
        )
    except DomainError as exc:
        raise APIErrorHTTPError(status.HTTP_400_BAD_REQUEST, CRUD_ERROR, str(exc)) from exc
