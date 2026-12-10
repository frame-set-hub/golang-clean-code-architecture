from datetime import datetime

from pydantic import BaseModel, ConfigDict


class UserEntity(BaseModel):
    """Public representation of a user (never includes password)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    first_name: str
    last_name: str
    created_at: datetime
    updated_at: datetime


class UserTokenEntity(BaseModel):
    """Access and refresh JWT pair."""

    access: str
    refresh: str


class UserTokenClaims(BaseModel):
    """Custom claims embedded inside JWT payloads."""

    id: int


class TokenPayload(BaseModel):
    """Decoded and validated JWT payload."""

    claims: UserTokenClaims
    sub: str
    exp: int
