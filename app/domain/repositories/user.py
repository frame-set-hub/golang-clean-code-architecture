from abc import ABC, abstractmethod

from app.domain.entities.user.request import UserRegisterRequest
from app.domain.entities.user.user import UserEntity
from app.domain.models.user import UserModel, UserPermissionModel, UserTokenModel


class IUserRepository(ABC):
    """Abstract persistence port for user accounts, tokens, and permissions."""

    @abstractmethod
    def get_user_by_email(self, email: str) -> UserModel | None:
        """Fetch a user model by email."""

    @abstractmethod
    def get_user_by_id(self, user_id: int) -> UserModel | None:
        """Fetch a user model by primary key id."""

    @abstractmethod
    def insert_user(self, request: UserRegisterRequest) -> UserEntity:
        """Persist a new user and return the public UserEntity."""

    @abstractmethod
    def upsert_oauth(self, user_id: int, access_token: str, refresh_token: str) -> None:
        """Create or update the single active token record for a user."""

    @abstractmethod
    def find_one_oauth_by_user_id(self, user_id: int) -> UserTokenModel | None:
        """Fetch the token row (including user) for a user id."""

    @abstractmethod
    def find_oauth_by_user_id_and_access_token(
        self,
        user_id: int,
        access_token: str,
    ) -> UserTokenModel | None:
        """Fetch the token row matching both user id and access token."""

    @abstractmethod
    def delete_oauth_by_user_id(self, user_id: int) -> None:
        """Delete the active token row for a user id."""

    @abstractmethod
    def get_user_permission_by_user_id(self, user_id: int) -> UserPermissionModel | None:
        """Fetch optional permission record for a user id."""
