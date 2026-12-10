from fastapi.responses import JSONResponse
from pydantic import BaseModel

ROUTER_CHECK_ERROR = "middlware-001"
JWT_AUTH_ERROR = "middlware-002"
REGISTER_USER_ERROR = "users-001"
LOGIN_USER_ERROR = "users-002"
REFRESH_TOKEN_ERROR = "users-003"
LOGOUT_USER_ERROR = "users-004"
CRUD_ERROR = "error"


class ErrorResponse(BaseModel):
    """Standard Go-compatible error payload."""

    trace_id: str
    message: str


class APIErrorHTTPError(Exception):
    """Domain-mapped HTTP error rendered with ErrorResponse."""

    def __init__(self, status_code: int, trace_id: str, message: str) -> None:
        self.status_code = status_code
        self.trace_id = trace_id
        self.message = message
        super().__init__(message)


class AuthenticationHTTPError(APIErrorHTTPError):
    """Raised when Bearer JWT authentication fails."""

    def __init__(self, message: str, trace_id: str = JWT_AUTH_ERROR) -> None:
        super().__init__(status_code=401, trace_id=trace_id, message=message)


def error_response(status_code: int, trace_id: str, message: str) -> JSONResponse:
    """Build a JSONResponse matching GoFiber's ErrorResponseType shape."""
    return JSONResponse(
        status_code=status_code,
        content=ErrorResponse(trace_id=trace_id, message=message).model_dump(),
    )
