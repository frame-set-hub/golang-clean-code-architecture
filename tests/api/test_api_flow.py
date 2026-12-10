from collections.abc import Iterator
from pathlib import Path

import pytest
from app.config.settings import Settings
from app.domain.models.base import Base
from app.domain.models.user import UserPermissionModel, UserTokenModel
from app.infrastructure.database.postgres.migrate import run_migrations
from app.infrastructure.fastapi.main import create_app
from app.interface.handlers.fastapi.dependencies import get_user_usecase
from app.interface.repositories.postgres.user_repository import PostgresUserRepository
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError


@pytest.fixture()
def client() -> Iterator[TestClient]:
    settings = Settings(
        APP_NAME="TEST CLEAN API",
        APP_VERSION="1.2.3",
        APP_SECRET_KEY="test-api-secret-key-at-least-32-bytes",
        APP_JWT_ACCESS_EXPIRES=3600,
        APP_JWT_REFRESH_EXPIRES=7200,
        APP_DATABASE_URL="sqlite+pysqlite:///:memory:",
    )
    app = create_app(settings)
    Base.metadata.create_all(bind=app.state.container.postgres_connector.engine)

    with TestClient(app) as test_client:
        yield test_client


def _register_user(
    client: TestClient,
    email: str = "john@example.com",
    password: str = "secret123",
    first_name: str = "John",
    last_name: str = "Doe",
) -> dict:
    res = client.post(
        "/api/v1/users/register",
        json={
            "email": email,
            "password": password,
            "first_name": first_name,
            "last_name": last_name,
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def _login_user(
    client: TestClient,
    email: str = "john@example.com",
    password: str = "secret123",
) -> dict:
    res = client.post(
        "/api/v1/users/login",
        json={"email": email, "password": password},
    )
    assert res.status_code == 200, res.text
    return res.json()


def test_health_docs_cors_and_404(client: TestClient) -> None:
    health = client.get("/api/v1/", headers={"Origin": "https://example.com"})
    assert health.status_code == 200
    assert health.json() == {"name": "TEST CLEAN API", "version": "1.2.3"}
    assert health.headers.get("access-control-allow-origin") == "*"

    docs = client.get("/docs")
    assert docs.status_code == 200

    not_found = client.get("/api/v1/nonexistent")
    assert not_found.status_code == 404
    assert not_found.json() == {
        "trace_id": "middlware-001",
        "message": "rotuer not found",
    }


def test_register_validation_and_duplicate_errors(client: TestClient) -> None:
    # Bad JSON / missing fields -> 400 (overridden from FastAPI 422)
    bad_body = client.post("/api/v1/users/register", json={"email": "a@b.com"})
    assert bad_body.status_code == 400
    assert bad_body.json()["trace_id"] == "users-001"

    # Invalid email pattern -> 400
    bad_email = client.post(
        "/api/v1/users/register",
        json={
            "email": "not-an-email",
            "password": "secret",
            "first_name": "Bad",
            "last_name": "Email",
        },
    )
    assert bad_email.status_code == 400
    assert bad_email.json() == {
        "trace_id": "users-001",
        "message": "email pattern is invalid",
    }

    # Over-72-byte password -> 400 users-001 (instead of bcrypt ValueError -> 500)
    too_long_password = client.post(
        "/api/v1/users/register",
        json={
            "email": "longpw@example.com",
            "password": "a" * 73,
            "first_name": "Long",
            "last_name": "Password",
        },
    )
    assert too_long_password.status_code == 400
    assert too_long_password.json() == {
        "trace_id": "users-001",
        "message": "password cannot be longer than 72 bytes",
    }

    # Valid registration -> 201 and no password exposed
    created = _register_user(client)
    assert created["email"] == "john@example.com"
    assert "password" not in created

    # Duplicate email -> 500 with clean message (no raw SQL)
    dup = client.post(
        "/api/v1/users/register",
        json={
            "email": "john@example.com",
            "password": "secret",
            "first_name": "John",
            "last_name": "Doe",
        },
    )
    assert dup.status_code == 500
    assert dup.json() == {
        "trace_id": "users-001",
        "message": "email already exists",
    }


def test_auth_profile_refresh_and_logout_lifecycle(client: TestClient) -> None:
    _register_user(client)

    # Wrong password -> 400 users-002
    bad_login = client.post(
        "/api/v1/users/login",
        json={"email": "john@example.com", "password": "wrong"},
    )
    assert bad_login.status_code == 400
    assert bad_login.json() == {
        "trace_id": "users-002",
        "message": "password is invalid",
    }

    # Profile without token -> 401 middlware-002
    no_auth = client.post("/api/v1/users/profile")
    assert no_auth.status_code == 401
    assert no_auth.json()["trace_id"] == "middlware-002"

    login_data = _login_user(client)
    assert "password" not in login_data["user"]
    access_token = login_data["token"]["access"]
    refresh_token = login_data["token"]["refresh"]

    # Refresh token passed as Bearer access -> 401 middlware-002
    refresh_as_access = client.post(
        "/api/v1/users/profile",
        headers={"Authorization": f"Bearer {refresh_token}"},
    )
    assert refresh_as_access.status_code == 401
    assert refresh_as_access.json()["trace_id"] == "middlware-002"

    # Profile POST and GET both succeed with access token
    profile_post = client.post(
        "/api/v1/users/profile",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert profile_post.status_code == 200
    assert profile_post.json()["email"] == "john@example.com"
    assert "password" not in profile_post.json()

    profile_get = client.get(
        "/api/v1/users/profile",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert profile_get.status_code == 200
    assert profile_get.json()["email"] == "john@example.com"

    # Refresh token -> 200 new tokens, bad refresh -> 400 users-003
    bad_refresh = client.post(
        "/api/v1/users/refresh-token",
        json={"refresh_token": "bad.token.value"},
    )
    assert bad_refresh.status_code == 400
    assert bad_refresh.json()["trace_id"] == "users-003"

    refreshed = client.post(
        "/api/v1/users/refresh-token",
        json={"refresh_token": refresh_token},
    )
    assert refreshed.status_code == 200
    refreshed_data = refreshed.json()
    new_access = refreshed_data["token"]["access"]
    new_refresh = refreshed_data["token"]["refresh"]

    assert new_access != access_token
    assert new_refresh != refresh_token

    # Old access token must be rejected immediately after refresh
    old_access_profile = client.get(
        "/api/v1/users/profile",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert old_access_profile.status_code == 401
    assert old_access_profile.json()["trace_id"] == "middlware-002"

    # Old refresh token must fail on logout
    old_refresh_logout = client.post(
        "/api/v1/users/logout",
        json={"refresh_token": refresh_token},
    )
    assert old_refresh_logout.status_code == 400
    assert old_refresh_logout.json()["trace_id"] == "users-004"

    # New access token succeeds
    new_access_profile = client.get(
        "/api/v1/users/profile",
        headers={"Authorization": f"Bearer {new_access}"},
    )
    assert new_access_profile.status_code == 200

    # Logout -> 200 null, and access token is subsequently rejected
    logout_res = client.post(
        "/api/v1/users/logout",
        json={"refresh_token": new_refresh},
    )
    assert logout_res.status_code == 200
    assert logout_res.json() is None

    after_logout = client.post(
        "/api/v1/users/profile",
        headers={"Authorization": f"Bearer {new_access}"},
    )
    assert after_logout.status_code == 401
    assert after_logout.json()["trace_id"] == "middlware-002"

    # Second logout -> 400 users-004
    second_logout = client.post(
        "/api/v1/users/logout",
        json={"refresh_token": new_refresh},
    )
    assert second_logout.status_code == 400
    assert second_logout.json()["trace_id"] == "users-004"

    # Bad logout body -> 400 users-004
    bad_logout_body = client.post("/api/v1/users/logout", json={})
    assert bad_logout_body.status_code == 400
    assert bad_logout_body.json()["trace_id"] == "users-004"


def test_crud_users_permissions_and_hidden_user_tokens(client: TestClient) -> None:
    u1 = _register_user(client, email="u1@example.com", first_name="Alice", last_name="One")
    _register_user(client, email="u2@example.com", first_name="Bob", last_name="Two")
    _register_user(client, email="u3@example.com", first_name="Alice", last_name="Three")

    # Seed one UserPermissionModel row
    session = client.app.state.container.postgres_connector.create_session()
    try:
        session.add(UserPermissionModel(user_id=u1["id"], permission="admin"))
        session.commit()
    finally:
        session.close()

    access_token = _login_user(client, email="u1@example.com")["token"]["access"]
    headers = {"Authorization": f"Bearer {access_token}"}

    # Describe users
    describe = client.get("/api/v1/data/users/describe", headers=headers)
    assert describe.status_code == 200
    desc_json = describe.json()
    assert desc_json["type"] == "record"
    assert desc_json["name"] == "user-model"
    assert "password" not in {f["name"] for f in desc_json["fields"]}

    # List users with pagination (trailing slash and without trailing slash)
    list_page1 = client.get("/api/v1/data/users/?_page=1&_pageSize=2", headers=headers)
    assert list_page1.status_code == 200
    body1 = list_page1.json()
    assert body1["page"] == 1
    assert body1["page_size"] == 2
    assert body1["total_data"] == 3
    assert body1["total_page"] == 2
    assert len(body1["data"]) == 2
    assert all("password" not in item for item in body1["data"])

    list_no_slash = client.get("/api/v1/data/users?_page=2&_pageSize=2", headers=headers)
    assert list_no_slash.status_code == 200
    assert len(list_no_slash.json()["data"]) == 1
    assert list_no_slash.json()["total_data"] == 3

    # Filter on real exposed column + ignore unknown column + ignore hidden column
    filtered = client.get(
        "/api/v1/data/users/?first_name=Alice&nonexistent=foo&password=fake",
        headers=headers,
    )
    assert filtered.status_code == 200
    filtered_json = filtered.json()
    assert filtered_json["total_data"] == 2
    assert {item["email"] for item in filtered_json["data"]} == {
        "u1@example.com",
        "u3@example.com",
    }

    # Detail
    detail = client.get(f"/api/v1/data/users/{u1['id']}", headers=headers)
    assert detail.status_code == 200
    detail_json = detail.json()
    assert detail_json["data"]["email"] == "u1@example.com"
    assert "password" not in detail_json["data"]

    missing_detail = client.get("/api/v1/data/users/99999", headers=headers)
    assert missing_detail.status_code == 400
    assert missing_detail.json()["trace_id"] == "error"

    bad_id = client.get("/api/v1/data/users/not-an-int", headers=headers)
    assert bad_id.status_code == 400
    assert bad_id.json()["trace_id"] == "error"

    bad_page = client.get("/api/v1/data/users/?_page=abc", headers=headers)
    assert bad_page.status_code == 400
    assert bad_page.json()["trace_id"] == "error"

    bad_datetime = client.get("/api/v1/data/users/?created_at=zzz", headers=headers)
    assert bad_datetime.status_code == 400
    assert bad_datetime.json()["trace_id"] == "error"

    # Security fix: user-tokens must NOT be exposed via generic CRUD
    for path in (
        "/api/v1/data/user-tokens/",
        "/api/v1/data/user-tokens/describe",
        "/api/v1/data/user-tokens/1",
    ):
        blocked = client.get(path, headers=headers)
        assert blocked.status_code == 400
        assert blocked.json() == {
            "trace_id": "error",
            "message": "Entity model not found",
        }

    # user-permissions remains browsable
    perms = client.get("/api/v1/data/user-permissions/", headers=headers)
    assert perms.status_code == 200
    assert perms.json()["total_data"] == 1
    assert perms.json()["data"][0]["permission"] == "admin"


def test_run_migrations_creates_postgres_tables(tmp_path: Path) -> None:
    db_file = tmp_path / "migrate_test.db"
    settings = Settings(APP_DATABASE_URL=f"sqlite+pysqlite:///{db_file}")
    migrated = run_migrations(settings)
    assert migrated == ["users", "user_tokens", "user_permissions"]
    assert db_file.exists()


def test_unhandled_exception_returns_structured_500() -> None:
    settings = Settings(
        APP_SECRET_KEY="test-api-secret-key-at-least-32-bytes",
        APP_DATABASE_URL="sqlite+pysqlite:///:memory:",
    )
    app = create_app(settings)

    def _raise_runtime_error() -> None:
        raise RuntimeError("boom")

    app.dependency_overrides[get_user_usecase] = _raise_runtime_error
    with TestClient(app, raise_server_exceptions=False) as err_client:
        res = err_client.post(
            "/api/v1/users/login",
            json={"email": "john@example.com", "password": "secret"},
        )
    assert res.status_code == 500
    assert res.json() == {"trace_id": "error", "message": "internal server error"}


def test_user_tokens_unique_constraint_and_upsert_oauth(client: TestClient) -> None:
    assert UserTokenModel.__table__.c.user_id.unique is True
    assert UserPermissionModel.__table__.c.user_id.unique is not True

    created = _register_user(client, email="unique@example.com")
    user_id = int(created["id"])

    session = client.app.state.container.postgres_connector.create_session()
    try:
        repo = PostgresUserRepository(session=session)
        repo.upsert_oauth(user_id, "acc-1", "ref-1")
        repo.upsert_oauth(user_id, "acc-2", "ref-2")

        count = session.scalar(
            select(func.count())
            .select_from(UserTokenModel)
            .where(UserTokenModel.user_id == user_id)
        )
        assert count == 1
        row = repo.find_one_oauth_by_user_id(user_id)
        assert row is not None
        assert row.access == "acc-2"
        assert row.refresh == "ref-2"

        session.add(UserTokenModel(user_id=user_id, access="dup", refresh="dup"))
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()
    finally:
        session.close()
