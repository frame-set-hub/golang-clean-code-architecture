from pydantic import BaseModel

from app.domain.entities.user.user import UserEntity, UserTokenEntity


class UserLoginResponse(BaseModel):
    """Response returned on successful login or token refresh."""

    user: UserEntity
    token: UserTokenEntity
