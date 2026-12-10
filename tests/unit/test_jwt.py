import time

import jwt
import pytest
from app.domain.entities.user.user import UserTokenClaims
from app.domain.exceptions import TokenError
from app.shared.authentication.jwt import JWTService


def _make_service(
    secret: str = "super-secret-test-key-32-bytes-minimum!",
    app_name: str = "My FastAPI App",
    access_expires: int = 3600,
    refresh_expires: int = 7200,
) -> JWTService:
    return JWTService(
        secret_key=secret,
        app_name=app_name,
        access_expires=access_expires,
        refresh_expires=refresh_expires,
    )


def test_jwt_sign_and_parse_access_and_refresh_claims() -> None:
    service = _make_service()
    claims = UserTokenClaims(id=42)

    access_token = service.create_access_token(claims)
    refresh_token = service.create_refresh_token(claims)

    access_raw = jwt.decode(
        access_token,
        "super-secret-test-key-32-bytes-minimum!",
        algorithms=["HS256"],
        audience=["user", "admin"],
    )
    refresh_raw = jwt.decode(
        refresh_token,
        "super-secret-test-key-32-bytes-minimum!",
        algorithms=["HS256"],
        audience=["user", "admin"],
    )

    assert access_raw["iss"] == "my-fastapi-app"
    assert access_raw["sub"] == "access-token"
    assert access_raw["aud"] == ["user", "admin"]
    assert access_raw["claims"] == {"id": 42}
    assert refresh_raw["sub"] == "refresh-token"
    assert refresh_raw["exp"] > access_raw["exp"]

    parsed_access = service.parse_token(access_token, expected_sub="access-token")
    parsed_refresh = service.parse_token(refresh_token, expected_sub="refresh-token")
    assert parsed_access.claims.id == 42
    assert parsed_refresh.claims.id == 42


def test_jwt_parse_rejects_wrong_subject() -> None:
    service = _make_service()
    refresh_token = service.create_refresh_token(UserTokenClaims(id=7))

    with pytest.raises(TokenError, match="token type is invalid"):
        service.parse_token(refresh_token, expected_sub="access-token")


def test_jwt_parse_expired_and_malformed_tokens() -> None:
    service = _make_service(access_expires=-10)
    expired_token = service.create_access_token(UserTokenClaims(id=1))

    with pytest.raises(TokenError, match="token had expired"):
        service.parse_token(expired_token)

    with pytest.raises(TokenError, match="token format is invalid"):
        service.parse_token("not-a-jwt")


def test_jwt_parse_rejects_wrong_audience_and_wrong_secret() -> None:
    service = _make_service()
    other_service = _make_service(secret="another-secret-key-32-bytes-minimum!")

    bad_aud_token = jwt.encode(
        {
            "claims": {"id": 1},
            "iss": "my-fastapi-app",
            "sub": "access-token",
            "aud": ["guest"],
            "exp": int(time.time()) + 60,
        },
        "super-secret-test-key-32-bytes-minimum!",
        algorithm="HS256",
    )
    with pytest.raises(TokenError, match="parse token failed"):
        service.parse_token(bad_aud_token)

    wrong_sig_token = other_service.create_access_token(UserTokenClaims(id=1))
    with pytest.raises(TokenError, match="parse token failed"):
        service.parse_token(wrong_sig_token)


def test_jwt_refresh_preserves_explicit_expiry() -> None:
    service = _make_service()
    explicit_exp = int(time.time()) + 12345
    token = service.create_refresh_token(UserTokenClaims(id=9), expires_at=explicit_exp)

    parsed = service.parse_token(token, expected_sub="refresh-token")
    assert parsed.exp == explicit_exp


def test_jwt_consecutive_tokens_differ_within_same_second() -> None:
    service = _make_service()
    claims = UserTokenClaims(id=1)

    token1 = service.create_access_token(claims)
    token2 = service.create_access_token(claims)
    assert token1 != token2

    decoded1 = jwt.decode(
        token1,
        "super-secret-test-key-32-bytes-minimum!",
        algorithms=["HS256"],
        audience=["user", "admin"],
    )
    decoded2 = jwt.decode(
        token2,
        "super-secret-test-key-32-bytes-minimum!",
        algorithms=["HS256"],
        audience=["user", "admin"],
    )
    assert decoded1["jti"] != decoded2["jti"]


def test_jwt_parse_rejects_wrong_issuer() -> None:
    service = _make_service()
    wrong_iss_token = jwt.encode(
        {
            "claims": {"id": 1},
            "iss": "other-app",
            "sub": "access-token",
            "aud": ["user", "admin"],
            "exp": int(time.time()) + 60,
        },
        "super-secret-test-key-32-bytes-minimum!",
        algorithm="HS256",
    )
    with pytest.raises(TokenError, match="parse token failed"):
        service.parse_token(wrong_iss_token)
