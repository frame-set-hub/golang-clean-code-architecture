# Architecture: how the code is organised

This project follows the same Clean Architecture layout as the Go template it was ported from. The idea is simple: **business rules sit in the middle and do not depend on the web framework or on how the database is queried.** Everything framework-specific lives in outer layers that plug into the middle.

> **สรุปสั้น (TH):** code แบ่งเป็น 4 layer ซ้อนกันเหมือนต้นฉบับ Go โดย business rule อยู่ตรงกลาง และไม่ผูกกับ FastAPI หรือวิธี query database ส่วนที่ผูกกับ framework อยู่ใน layer ข้างนอกทั้งหมด หน้านี้อธิบายว่าแต่ละ layer มีอะไร, request หนึ่งครั้งวิ่งผ่าน layer ไหนบ้าง, กฎที่ทำให้ layer แยกกันได้จริง และ trade-off ที่เลือก

## 1. The four layers

> **TH:** กล่องข้างนอกห่อกล่องข้างใน code import ได้เฉพาะจาก layer ของตัวเองหรือ layer ที่อยู่ข้างใน ห้าม import ย้อนออกไปข้างนอก (มี unit test ตรวจกฎนี้ครบทุก layer และ helper) ส่วน `shared/` กับ `config/` เป็น helper ที่อยู่ด้านข้าง และ import แค่ ① domain

![The four layers: infrastructure wraps interface, which wraps usecases, which wraps domain](images/architecture-layers.png)

Each box is a layer, and outer boxes wrap inner ones. Code may import from its own layer or from a layer inside it, never from a layer outside it.

| Layer | Folder | Job |
|---|---|---|
| ① Domain | [`app/domain/`](../app/domain) | The business vocabulary: request/response entities, database table models, repository **interfaces** (abstract classes), domain errors |
| ② Use cases | [`app/usecases/`](../app/usecases) | The business rules: registration, login, token refresh, logout, generic CRUD |
| ③ Interface | [`app/interface/`](../app/interface) | Adapters: FastAPI routers turn HTTP into use-case calls; repositories implement the domain interfaces with PostgreSQL / MongoDB |
| ④ Infrastructure | [`app/infrastructure/`](../app/infrastructure) | Frameworks and drivers: builds the FastAPI app, creates database connections, runs migrations |

Two helper packages sit beside the layers and import only the domain:

- [`app/shared/`](../app/shared): JWT signing (PyJWT) and password hashing (bcrypt), which implement the domain's `ITokenService` and `IPasswordHasher` interfaces, plus slug and schema helpers.
- [`app/config/`](../app/config): settings loaded from `APP_*` environment variables, and the list of models exposed by the generic CRUD API.

## 2. Folder map

> **TH:** แผนที่ folder พร้อมคำอธิบายสั้น ๆ ว่าแต่ละส่วนทำอะไร test ของ backend อยู่ใน `tests/` (แยกเป็น unit, usecase, api) ส่วน test ของ frontend อยู่ใน `frontend/src/test/`

```text
app/
├── domain/                     ① business vocabulary: no FastAPI code; the only database code is the table definitions
│   ├── entities/               Pydantic shapes: UserEntity, UserLoginResponse, DataListResponse, ...
│   ├── models/                 SQLAlchemy tables: users, user_tokens, user_permissions
│   ├── repositories/           interfaces: IUserRepository, ICRUDRepository, ITokenService, IPasswordHasher
│   └── exceptions.py           DomainError and subclasses (no HTTP status codes here)
├── usecases/                   ② business rules
│   ├── user/user_usecase.py    register, login, refresh, logout, authenticate a token
│   └── crud/crud_usecase.py    list, detail and describe for any registered model
├── interface/                  ③ adapters
│   ├── handlers/fastapi/       routers (user.py, crud.py, monitor.py), auth dependency, error format
│   └── repositories/           postgres/ and mongodb/ implementations, plus crud_factory.py
├── infrastructure/             ④ frameworks and drivers
│   ├── fastapi/main.py         create_app(): middleware, error handlers, dependency container
│   └── database/               PostgreSQL and MongoDB connectors, migrate.py
├── shared/                     JWT + bcrypt implementations, slug and schema helpers
└── config/                     settings.py (APP_* variables), crud_models.py (model registry)

tests/                          backend tests
├── unit/                       small pure functions + the architecture rule test
├── usecase/                    business rules with fake in-memory repositories
└── api/                        full HTTP flow through FastAPI's TestClient on SQLite

frontend/                       React app (bonus), tests in frontend/src/test/
```

## 3. Follow one request: `POST /api/v1/users/login`

> **TH:** ไล่ลำดับ request `POST /api/v1/users/login` ทั้ง 6 ขั้น (สีกล่องตรงกับรูป layer ด้านบน):
>
> 1. **Router** (`interface/handlers/fastapi/user.py`): รับ request และให้ FastAPI validate JSON เข้า `UserLoginRequest` ถ้า body ผิดตอบ `400 users-002` ทันทีก่อนถึง business logic
> 2. **Dependency injection** (`dependencies.py`): `Depends(get_user_usecase)` เปิด database session ราย request ห่อด้วย `PostgresUserRepository` แล้วประกอบ `UserUsecase` ร่วมกับ JWT service และ password hasher ที่สร้างไว้ครั้งเดียวใน `create_app()` (`main.py`)
> 3. **UserUsecase** (`user_usecase.py`): ดึง user ตาม email, ตรวจ bcrypt hash, sign access + refresh token แล้วบันทึก (1 active session ต่อ user) โดยเห็นแค่ interface จึง test ด้วยของปลอมได้
> 4. **UserRepository** (`PostgresUserRepository`): จุดเดียวใน flow นี้ที่คุยกับ PostgreSQL ผ่าน SQLAlchemy
> 5. **Response**: คืน `UserLoginResponse` ผ่าน `response_model` ซึ่ง `UserEntity` ไม่มี field `password` จึงไม่เสี่ยงหลุด password hash
> 6. **Error path**: ถ้า email/password ผิด use case จะ raise `InvalidCredentialsError` (domain error เปล่า) แล้วให้ HTTP layer แปลงเป็น `400 {"trace_id": "users-002", "message": "password is invalid"}`

![Login request flow through Router, UserUsecase, UserRepository and PostgreSQL](images/login-flow.png)

Box colours match the layer diagram: blue is ③ interface, green is ② use cases.

1. **Router**, [`interface/handlers/fastapi/user.py`](../app/interface/handlers/fastapi/user.py): receives the request. FastAPI validates the JSON body into `UserLoginRequest`; a bad body returns `400 users-002` before any business code runs.
2. **Dependency injection**, [`interface/handlers/fastapi/dependencies.py`](../app/interface/handlers/fastapi/dependencies.py): before the handler runs, `Depends(get_user_usecase)` opens a database session for this request, wraps it in `PostgresUserRepository`, and builds `UserUsecase` with it. The JWT service and password hasher it also receives were created once, in `create_app()` ([`main.py`](../app/infrastructure/fastapi/main.py)).
3. **UserUsecase**, [`usecases/user/user_usecase.py`](../app/usecases/user/user_usecase.py): the business rule. Load the user by email, check the bcrypt hash, sign an access token and a refresh token, and store them (one active session per user). It only sees the interfaces `IUserRepository`, `ITokenService` and `IPasswordHasher`, so it can be tested with fakes.
4. **UserRepository** (the class is `PostgresUserRepository`), [`interface/repositories/postgres/user_repository.py`](../app/interface/repositories/postgres/user_repository.py): the only place in this flow that talks to the database, through SQLAlchemy.
5. **Response**: the handler returns `UserLoginResponse`, and FastAPI serialises it with the declared `response_model`. `UserEntity` has no password field, so the password hash cannot leak by accident.
6. **Error path** (bottom of the diagram): the use case raises `InvalidCredentialsError`, a plain domain error. Only the HTTP layer decides what that means for the client, and answers in the same format as the Go version:

```json
{ "trace_id": "users-002", "message": "password is invalid" }
```

## 4. Rules that keep the layers clean

> **TH:** กฎ 4 ข้อที่ทำให้ layer แยกกันได้จริง: (1) มี test ตรวจ import ครบทุก layer และ helper (2) error ใน domain ไม่มี HTTP status code ปนอยู่ (3) use case รับ dependency ผ่าน constructor ทำให้ test ใช้ของปลอมแทน database ได้ (4) database connection สร้างครั้งเดียวต่อ process และสร้างตอนใช้งานครั้งแรก

- **The dependency rule is tested.** [`tests/unit/test_architecture_imports.py`](../tests/unit/test_architecture_imports.py) parses every file in `app/domain`, `app/usecases`, `app/interface`, `app/shared`, and `app/config` and fails if any module violates its import boundary.
- **Errors carry no HTTP knowledge.** [`app/domain/exceptions.py`](../app/domain/exceptions.py) defines plain Python exceptions. Status codes and `trace_id` values are chosen in [`interface/handlers/fastapi/`](../app/interface/handlers/fastapi). One catch-all handler turns anything unexpected into `500 {"trace_id": "error", "message": "internal server error"}`.
- **Dependencies are injected, not imported.** Use cases receive their repositories and services through their constructor. `create_app()` builds the shared services once, and FastAPI's `Depends` hands them to each request. Tests swap in SQLite or in-memory fakes the same way.
- **Connections are created once and lazily.** One SQLAlchemy engine and one MongoDB client per process, opened on first use. The app starts even when a database is down. Each request gets its own session, closed when the request ends.

## 5. Design decisions and trade-offs

> **TH:** สรุป 8 การตัดสินใจหลัก พร้อมข้อเสียและขั้นถัดไป:
>
> 1. **SQLAlchemy model อยู่ใน `domain/models`** (ตามต้นฉบับ Go ไม่ต้องเขียน mapping layer ซ้ำสำหรับ 3 table) → `domain` พึ่ง SQLAlchemy อยู่บ้าง ถ้าเอา strict ให้ใช้ plain dataclass แล้ว map ใน `interface/repositories`
> 2. **ใช้ SQLAlchemy และ endpoint แบบ sync** (เรียบง่าย FastAPI ส่งไป run ใน thread pool ให้อัตโนมัติ) → ถ้า concurrency สูงมาก ค่อยเปลี่ยนเป็น async SQLAlchemy + `asyncpg`
> 3. **ใช้ script `create_all()` ทำ migration** (เหมือน `AutoMigrate` ของ Go ไม่ต้องเพิ่ม tool) → แก้โครงสร้าง table เดิมไม่ได้ ถ้า schema เริ่มเปลี่ยนให้ใช้ Alembic
> 4. **1 user มี active session ได้ 1 อัน** (1 row ใน `user_tokens` ต่อ user เหมือน Go) → login เครื่องที่ 2 จะดีดเครื่องแรกออก ถ้าจะรองรับหลายเครื่องต้องแยกตาราง `sessions`
> 5. **คง Generic CRUD API ไว้พร้อม allow-list** (แต่ละ model ประกาศว่า expose ไหมและซ่อน field ไหน) → ยังไม่ตรวจ `user_permission` เหมือน Go ต้องเพิ่มการเช็กสิทธิ์ก่อนเปิด write endpoint
> 6. **คง error code ของ Go ไว้ตรงทุกตัวอักษร** (รวมคำสะกดผิด `middlware-001`, `rotuer not found` เพื่อให้ client เดิมไม่พัง) → ค่อยแก้คำสะกดใน API v2
> 7. **Backend test run บน in-memory SQLite** (เร็ว ไม่ต้องเปิด Docker) → SQLite ยืดหยุ่นกว่า PostgreSQL (เคยมี bug filter วันที่ผิดที่โผล่เฉพาะบน PostgreSQL) ขั้นถัดไป run API test กับ PostgreSQL จริงใน CI
> 8. **ไม่มีกฎความยาวขั้นต่ำของ password** (เหมือน Go) → รับ string ว่าง `""` ได้ (บังคับแค่เพดาน 72 bytes ของ bcrypt) ขั้นถัดไปเพิ่มความยาวขั้นต่ำใน `UserRegisterRequest`

| Decision | Why | Trade-off, or what I would do next |
|---|---|---|
| SQLAlchemy models live in `domain/models` | Mirrors the Go template, which keeps GORM-tagged structs in `domain/models`. Avoids a second mapping layer for three tables. | The domain depends on SQLAlchemy. A stricter version keeps plain dataclasses in the domain and maps them inside `interface/repositories`. |
| Synchronous SQLAlchemy and endpoints | Simple and correct; FastAPI runs sync endpoints in a thread pool. | For high concurrency, switch to async SQLAlchemy with asyncpg. |
| `create_all()` migration script | Same behaviour as Go's `AutoMigrate`, no extra tooling. | Cannot alter existing tables. Use Alembic once the schema starts changing. |
| One active session per user | Same as the Go version (one `user_tokens` row per user). | Logging in on a second device logs out the first. A sessions table would allow several devices. |
| Generic CRUD API kept, with an allow-list | It is a feature of the original and useful for admin screens. Each model now declares whether it is exposed and which fields are hidden. | The user's permission is passed to the CRUD use case but not yet checked, same as in Go. That check must come before any write endpoints. |
| Go error codes kept exactly, typos included (`middlware-001`, `rotuer not found`) | Clients of the Go API keep working unchanged. | Fix the spelling in a versioned v2 API. |
| Backend tests run on in-memory SQLite | Fast and needs no setup: the suite runs in a few seconds without Docker. | SQLite is more forgiving than PostgreSQL. One bug in this port (an invalid date filter crashed the request) only appeared on PostgreSQL and was caught by manual end-to-end testing. Next: run the API tests against PostgreSQL in CI. |
| No password rules | Same as the Go version. | An empty string is accepted as a password (only bcrypt's 72-byte ceiling is enforced). Next: a minimum length, checked in `UserRegisterRequest`. |

## 6. How to add a new model

> **TH:** เพิ่ม model ใหม่ได้ใน 4 ขั้น:
>
> 1. สร้าง class ใน `app/domain/models/` (SQLAlchemy สำหรับ PostgreSQL หรือ Pydantic สำหรับ MongoDB) พร้อมประกาศ 4 attribute: `table_name` (ชื่อตาราง/collection), `datasource` (`POSTGRESQL`/`MONGODB`), `crud_exposed` (เปิดให้เรียกผ่าน `/api/v1/data/...` หรือไม่), และ `hidden_fields` (column ลับที่ห้ามคืนออก API)
> 2. นำไปลงทะเบียนใน `CRUD_MODELS` ที่ `app/config/crud_models.py`
> 3. ถ้าเป็น PostgreSQL ให้ run migration: `uv run python -m app.infrastructure.database.postgres.migrate`
> 4. API `/api/v1/data/<slug>/`, `/<slug>/{id}` และ `/<slug>/describe` จะพร้อมใช้งานทันที (slug แปลง `_` เป็น `-` เช่น `user_permissions` → `user-permissions`) ส่วน frontend สร้าง column/filter จาก `data_schema` อัตโนมัติ แค่เพิ่ม slug ใน `EXPOSED_SLUGS` (`frontend/src/types/api.ts`)

1. Create the model in `app/domain/models/`: a SQLAlchemy class for PostgreSQL, or a Pydantic class for MongoDB (see `SampleMongoItem` in [`tests/usecase/test_crud_usecase_mongo.py`](../tests/usecase/test_crud_usecase_mongo.py)). Declare:
   - `table_name = "your_table"` (the table or collection name)
   - `datasource = DatasourceType.POSTGRESQL` or `DatasourceType.MONGODB`
   - `crud_exposed = True`, or `False` to keep it out of `/api/v1/data/...`
   - `hidden_fields = frozenset({...})` for columns that must never be returned
2. Add it to `CRUD_MODELS` in [`app/config/crud_models.py`](../app/config/crud_models.py).
3. For PostgreSQL models, create the table: `uv run python -m app.infrastructure.database.postgres.migrate`
4. The model is now served at `/api/v1/data/<slug>/`, `/<slug>/{id}` and `/<slug>/describe`. The slug is the table name with `_` replaced by `-` (for example `user_permissions` becomes `user-permissions`).

The frontend's data browser builds its columns and filters from the `data_schema` returned with each list response, so no new screen is needed. Only the drop-down list needs the new slug, in `EXPOSED_SLUGS` in [`frontend/src/types/api.ts`](../frontend/src/types/api.ts).

## 7. Tests

> **TH:** test ทั้งหมด 44 ตัว run ได้โดยไม่ต้องมี database แบ่งเป็น 4 ชุด (และทดสอบ end-to-end บน PostgreSQL 15 ผ่าน `docker compose`, nginx proxy และ browser จริงแล้ว):
>
> - **Unit (19)** (`tests/unit/`): กฎ JWT, bcrypt, slug/schema helper, type-check ของ filter และกรอง field ขาเขียน, กฎ import ครบทุก layer
> - **Use case (4)** (`tests/usecase/`): business rule ด้วย in-memory repository ปลอม และฝั่ง MongoDB (รวม write sanitization) ด้วย `mongomock`
> - **API (7)** (`tests/api/`): HTTP flow เต็มรูปแบบบน in-memory SQLite (register, login, profile, refresh, logout, CRUD, token uniqueness, error format)
> - **Frontend (14)** (`frontend/src/test/`): API client (refresh token + กัน concurrent `401` retry), หน้า login/register (รวม inline validation), redirect เมื่อยังไม่ login, logout, และ data browser (pagination, reset state เมื่อเปลี่ยน history, กัน stale response)

| Suite | Folder | What it covers | Needs a database? |
|---|---|---|---|
| Unit (19) | [`tests/unit/`](../tests/unit) | JWT rules, bcrypt, slug and schema helpers, filter type and write-field checks, the architecture import rules | No |
| Use case (4) | [`tests/usecase/`](../tests/usecase) | Business rules with fake in-memory repositories; the MongoDB path (including write sanitization) with `mongomock` | No |
| API (7) | [`tests/api/`](../tests/api) | Full HTTP flow: register, login, profile, refresh, logout, CRUD, token uniqueness, error formats | No (in-memory SQLite) |
| Frontend (14) | [`frontend/src/test/`](../frontend/src/test) | Token refresh (including concurrent 401 guard) and retry in the API client; login and register pages (including inline validation); redirect to login without a session; logout; data browser (pagination, history reset, stale response guard) | No |

Run with `uv run pytest -q` and `cd frontend && npm test`. The full stack was also checked end-to-end with `docker compose` on PostgreSQL 15, through the nginx proxy and in a browser.

---

Diagram sources are in [`docs/diagrams/`](diagrams): `layers.html` (open it in a browser) and `login-flow.mmd` (Mermaid).
