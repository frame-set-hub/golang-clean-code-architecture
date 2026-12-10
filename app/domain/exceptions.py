"""Domain-level exceptions translated by outer interface adapters."""


class DomainError(Exception):
    """Base class for all domain and usecase errors."""


class InvalidEmailError(DomainError):
    """Raised when an email address fails format validation."""


class InvalidPasswordError(DomainError):
    """Raised when a password fails validation, such as exceeding bcrypt's 72-byte limit."""


class DuplicateEmailError(DomainError):
    """Raised when registering with an email that already exists."""


class InvalidCredentialsError(DomainError):
    """Raised when login credentials are invalid or user is not found."""


class TokenError(DomainError):
    """Raised when a JWT is malformed, expired, wrong type, or revoked."""


class EntityNotFoundError(DomainError):
    """Raised when a requested CRUD model or record does not exist."""


class UnsupportedDatasourceError(DomainError):
    """Raised when a CRUD model targets an unsupported datasource."""


class CrudError(DomainError):
    """Raised for invalid CRUD query parameters or operations."""
