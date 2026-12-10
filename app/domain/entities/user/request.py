import re

from pydantic import BaseModel

_EMAIL_PATTERN = re.compile(r"^[\w\-\.]+@([\w-]+\.)+[\w-]{2,4}$")


class UserRegisterRequest(BaseModel):
    """Payload to register a new user account."""

    email: str
    password: str
    first_name: str
    last_name: str

    def is_email(self) -> bool:
        """Validate email format using the same regex as the Go reference."""
        return bool(_EMAIL_PATTERN.fullmatch(self.email))


class UserLoginRequest(BaseModel):
    """Payload to authenticate an existing user."""

    email: str
    password: str


class UserRefreshTokenRequest(BaseModel):
    """Payload to refresh an access token or log out."""

    refresh_token: str
