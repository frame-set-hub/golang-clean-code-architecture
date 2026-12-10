from abc import ABC, abstractmethod

from app.domain.entities.user.user import TokenPayload, UserTokenClaims


class ITokenService(ABC):
    """Abstract interface for JWT signing and verification."""

    @abstractmethod
    def create_access_token(self, claims: UserTokenClaims) -> str:
        """Sign a new access JWT."""

    @abstractmethod
    def create_refresh_token(
        self,
        claims: UserTokenClaims,
        expires_at: int | None = None,
    ) -> str:
        """Sign a new refresh JWT, optionally preserving an explicit exp timestamp."""

    @abstractmethod
    def parse_token(self, token: str, expected_sub: str | None = None) -> TokenPayload:
        """Decode and validate a JWT, optionally enforcing the expected subject."""


class IPasswordHasher(ABC):
    """Abstract interface for password hashing and verification."""

    @abstractmethod
    def hash_password(self, plain_password: str) -> str:
        """Hash a plaintext password."""

    @abstractmethod
    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """Verify a plaintext password against its stored hash."""
