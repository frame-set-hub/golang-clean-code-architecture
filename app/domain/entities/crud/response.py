from typing import Any

from pydantic import BaseModel


class DataResponse(BaseModel):
    """Single-item generic CRUD response."""

    code: int = 200
    data: Any
    message: str = ""
    data_schema: dict[str, Any] | None = None


class DataListResponse(BaseModel):
    """Paginated list generic CRUD response."""

    code: int = 200
    data: list[Any]
    page: int
    page_size: int
    total_page: int
    total_data: int
    message: str = ""
    data_schema: dict[str, Any] | None = None
