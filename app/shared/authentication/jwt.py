import time
from typing import ClassVar
from uuid import uuid4

import bcrypt
import jwt

from app.domain.entities.user.user import TokenPayload, UserTokenClaims
from app.domain.exceptions import InvalidPasswordError, TokenError
from app.domain.repositories.auth import IPasswordHasher, ITokenService


class BcryptPasswordHasher(IPasswordHasher):
    """Password hasher using bcrypt directly with cost factor 10."""

    def __init__(self, rounds: int = 10) -> None:
        self._rounds = rounds

    def hash_password(self, plain_password: str) -> str:
        raw = plain_password.encode("utf-8")
        if len(raw) > 72:
            raise InvalidPasswordError("password cannot be longer than 72 bytes")
        salt = bcrypt.gensalt(rounds=self._rounds)
        try:
            hashed = bcrypt.hashpw(raw, salt)
        except ValueError as exc:
            raise InvalidPasswordError("password cannot be longer than 72 bytes") from exc
        return hashed.decode("utf-8")

    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        try:
            return bcrypt.checkpw(
                plain_password.encode("utf-8"),
                hashed_password.encode("utf-8"),
            )
        except ValueError:
            return False


class JWTService(ITokenService):
    """HS256 JWT token issuer and verifier."""

    ACCESS_SUBJECT: ClassVar[str] = "access-token"
    REFRESH_SUBJECT: ClassVar[str] = "refresh-token"
    AUDIENCE: ClassVar[list[str]] = ["user", "admin"]

    def __init__(
        self,
        secret_key: str,
        app_name: str,
        access_expires: int,
        refresh_expires: int,
    ) -> None:
        self._secret_key = secret_key
        self._app_name = app_name
        self._access_expires = access_expires
        self._refresh_expires = refresh_expires

    @property
    def issuer(self) -> str:
        return self._app_name.lower().replace(" ", "-")

    def _sign_token(
        self,
        claims: UserTokenClaims,
        subject: str,
        expires_at: int,
    ) -> str:
        now = int(time.time())
        payload = {
            "claims": {"id": claims.id},
            "iss": self.issuer,
            "sub": subject,
            "aud": self.AUDIENCE,
            "exp": expires_at,
            "nbf": now,
            "iat": now,
            "jti": uuid4().hex,
        }
        return jwt.encode(payload, self._secret_key, algorithm="HS256")

    def create_access_token(self, claims: UserTokenClaims) -> str:
        expires_at = int(time.time()) + self._access_expires
        return self._sign_token(claims, self.ACCESS_SUBJECT, expires_at)

    def create_refresh_token(
        self,
        claims: UserTokenClaims,
        expires_at: int | None = None,
    ) -> str:
        target_exp = (
            expires_at
            if expires_at is not None
            else int(time.time()) + self._refresh_expires
        )
        return self._sign_token(claims, self.REFRESH_SUBJECT, target_exp)

    def parse_token(self, token: str, expected_sub: str | None = None) -> TokenPayload:
        if not token or not token.strip():
            raise TokenError("token format is invalid")

        try:
            decoded = jwt.decode(
                token,
                self._secret_key,
                algorithms=["HS256"],
                audience=self.AUDIENCE,
                issuer=self.issuer,
            )
        except jwt.ExpiredSignatureError as exc:
            raise TokenError("token had expired") from exc
        except jwt.InvalidSignatureError as exc:
            raise TokenError(f"parse token failed: {exc}") from exc
        except jwt.DecodeError as exc:
            raise TokenError("token format is invalid") from exc
        except jwt.InvalidTokenError as exc:
            raise TokenError(f"parse token failed: {exc}") from exc

        raw_claims = decoded.get("claims")
        if not isinstance(raw_claims, dict) or "id" not in raw_claims:
            raise TokenError("claims type is invalid")

        try:
            claims = UserTokenClaims(id=int(raw_claims["id"]))
        except (TypeError, ValueError) as exc:
            raise TokenError("claims type is invalid") from exc

        subject = str(decoded.get("sub", ""))
        if expected_sub is not None and subject != expected_sub:
            raise TokenError("token type is invalid")

        exp = int(decoded.get("exp", 0))
        return TokenPayload(claims=claims, sub=subject, exp=exp)
