# Changes from the Go original

The original is a starter template, and parts of it are marked unfinished in the code (for example `// not finished yet` in the CRUD repository, and stubbed create/update/delete use cases). The notes below are what I found while porting it, file by file. This page lists:

1. [Where each Go file went](#1-where-each-go-file-went)
2. [Issues found in the original and how this version handles them](#2-issues-found-in-the-original)
3. [Behaviour kept on purpose for compatibility](#3-kept-on-purpose)

Every Go link below points to a fixed commit of the upstream repository ([`be30c67`][upstream]), so the line numbers will not drift.

> **สรุปสั้น (TH):** ต้นฉบับเป็น starter template และมีบางส่วนที่ผู้เขียนระบุไว้ว่ายังทำไม่เสร็จ หน้านี้รวบรวมสิ่งที่เจอระหว่าง port ทีละ file แบ่งเป็น 3 ส่วน: (1) file Go แต่ละตัวย้ายไปอยู่ที่ไหน (2) ปัญหา 10 ข้อที่เจอในต้นฉบับและวิธีแก้ (3) พฤติกรรมที่ตั้งใจคงไว้เหมือน Go เพื่อให้ client เดิมใช้ต่อได้ link ไปยัง code Go ทุกอันชี้ไปที่ commit ตายตัว เลขบรรทัดจึงไม่เลื่อน

## 1. Where each Go file went

> **TH:** ตารางจับคู่ file Go ทุกตัวกับ file Python ที่มาแทน โครงสร้าง folder แทบตรงกัน 1:1 ต่างกันแค่การประกอบ app (wiring) ที่ย้ายออกจาก domain ไปไว้ที่ infrastructure

| Original Go (`src/...`) | Python (`app/...`) | Role |
|---|---|---|
| `config/config.go` | `config/settings.py` | Settings from `APP_*` environment variables and `.env` |
| `config/crudModels.go` | `config/crud_models.py` | Models exposed by the generic CRUD API |
| `domain/entities/application.go` | `infrastructure/fastapi/main.py` (`AppContainer`) | Wiring of use cases and services (moved out of the domain, see issue 6) |
| `domain/entities/user/*.go` | `domain/entities/user/{user,request,response}.py` | User, token, request and response shapes |
| `domain/entities/crud/*.go` | `domain/entities/crud/{models,response}.py` | Datasource type, CRUD response shapes |
| `domain/entities/monitor/monitor.go` | `domain/entities/monitor/monitor.py` | Health-check response |
| `domain/models/user.go` | `domain/models/{base,user}.py` | Database tables (GORM structs became SQLAlchemy models) |
| `domain/repositories/*.go` | `domain/repositories/{user,crud,auth}.py` | Repository interfaces, plus new interfaces for the JWT service and password hasher |
| `usecases/user/userUsecase.go` | `usecases/user/user_usecase.py` | Register, login, refresh, logout, authenticate |
| `usecases/crud/crudUsecase.go` | `usecases/crud/crud_usecase.py` | Generic list, detail, describe |
| `interface/handlers/gofiber/modules/*/*.go` | `interface/handlers/fastapi/{user,crud,monitor}.py` | HTTP endpoints |
| `interface/handlers/gofiber/entities/response.go` | `interface/handlers/fastapi/response.py` | `{trace_id, message}` error format |
| `infrastructure/gofiber/server/middlewares.go` | `interface/handlers/fastapi/dependencies.py` and `infrastructure/fastapi/main.py` | JWT auth, CORS, access log, 404 handler |
| `infrastructure/gofiber/main.go`, `server/*.go` | `infrastructure/fastapi/main.py`, `app/__main__.py` | App factory and server entry point |
| `interface/repositories/crud/crudRepository.go` | `interface/repositories/crud_factory.py` | Picks the PostgreSQL or MongoDB repository for a model |
| `interface/repositories/postgres/*/*.go` | `interface/repositories/postgres/{user,crud}_repository.py` | PostgreSQL repositories |
| `interface/repositories/mongodb/crud/crudRepository.go` | `interface/repositories/mongodb/crud_repository.py` | MongoDB repository |
| `infrastructure/database/postgres/{connector.go,migration/main.go}` | `infrastructure/database/postgres/{connector,migrate}.py` | Engine and table creation |
| `infrastructure/database/mongodb/connector.go` | `infrastructure/database/mongodb/connector.py` | MongoDB client |
| `shared/authentication/JWTAuthentication.go` | `shared/authentication/jwt.py` | JWT signing and checking, bcrypt hashing |
| `shared/{converter,utils}.go`, `shared/crud/*.go` | `shared/converter.py`, `shared/crud/avro_schema.py` | Slug conversion and schema generation |
| `infrastructure/gofiber/docs/*` (swag output) | *(not needed)* | FastAPI generates the OpenAPI spec at `/docs` |

## 2. Issues found in the original

> **TH:** สรุป 10 ข้อ เรียงจากผลกระทบมากไปน้อย (ข้อ 1 ถึง 4 ยืนยันแล้วด้วยการ run code Go จริงบน PostgreSQL 15)
>
> 1. user ที่ login แล้วอ่าน token ของ user ทุกคนได้ผ่าน `/data/user-tokens/` → ปิด endpoint นี้ และซ่อน field ลับทุกตัว
> 2. ทุก request ไปที่ `/data` เปิด database connection pool ใหม่และไม่เคยปิด → สร้าง connection ครั้งเดียวตอนเริ่ม app
> 3. list ของ PostgreSQL นับจำนวนทั้งหมดผิด (ได้แค่จำนวนในหน้านั้น) ทำให้แบ่งหน้าไม่ได้ → ใช้ `COUNT(*)`
> 4. filter ใน query string ถูกทิ้งเงียบ ๆ → filter ใช้ได้จริง และตรวจชนิดข้อมูลก่อน query
> 5. refresh token หมดอายุพร้อม access token → ใช้ค่าอายุของ refresh token ที่ถูกต้อง
> 6. มี import 2 จุดที่ผิดกฎ dependency ของ Clean Architecture เอง → ย้าย wiring ไปที่ infrastructure และส่ง interface ผ่าน constructor
> 7. email ซ้ำแล้วได้ error ดิบจาก database กลับไปที่ client → ตอบ `"email already exists"`
> 8. token ที่ออกภายในวินาทีเดียวกันเหมือนกันทุก byte → ใส่ `jti` แบบสุ่มในทุก token
> 9. logout ตอบ error code ผิด (`users-003`) → ตอบ `users-004`
> 10. ชื่อ issuer ใน token ยังมีช่องว่าง (เรื่องเล็ก) → แทนช่องว่างด้วย `-`
>
> ทุกข้อมี link ไปยังบรรทัดใน code Go และระบุ test ที่พิสูจน์การแก้ไว้ (ยกเว้นข้อ 2 ซึ่งพิสูจน์ด้วยการวัดจำนวน connection)

Ordered by impact. Under each issue, "Test" names the test that fails if the fix is removed. Issues 1 to 4 were reproduced by running the original Go code against PostgreSQL 15.

### 1. Any logged-in user can read every user's tokens

- **Where in Go:** the `user_tokens` model is registered in the generic CRUD API ([crudModels.go#L11][g-registry]), and its `access` and `refresh` fields are included in the JSON ([models/user.go#L33-L34][g-token-json]).
- **Impact:** `GET /api/v1/data/user-tokens/` returns every user's current tokens, so any user can act as any other user. Reproduced: a second user read the first user's access token.
- **Fix:** each model declares `crud_exposed` and `hidden_fields`. `user-tokens` is not exposed, and `password`, `access` and `refresh` are never returned or filterable through the CRUD API.
- **Test:** [`test_crud_users_permissions_and_hidden_user_tokens`][t-api]

> **TH:** ใน Go ลงทะเบียน `user_tokens` ไว้ใน generic CRUD และ serialize field `access`/`refresh` ออก JSON ตรง ๆ ทำให้ user ใดก็ได้ที่ login แล้วเรียก `GET /api/v1/data/user-tokens/` ขโมย token ของทุกคนได้ (reproduce แล้ว: user ที่ 2 อ่าน access token ของ user แรกได้จริง) — แก้โดยให้แต่ละ model ประกาศ `crud_exposed` และ `hidden_fields` ปิด `user-tokens` และห้ามคืน/filter field `password`, `access`, `refresh`

### 2. Every data request opens a database connection pool that is never closed

- **Where in Go:** each CRUD request creates a new use case ([crud.go#L38][g-crud-new]), which creates a new repository ([crudRepository.go#L28][g-factory]), which opens a new pool with `gorm.Open` ([postgres crudRepository.go#L22][g-pg-handler], [connector.go#L30][g-gorm-open]).
- **Impact:** open connections grow with every `/data` request until PostgreSQL refuses new ones (its default limit is 100). Reproduced: 30 requests took the count from 3 to 33.
- **Fix:** one database engine and one MongoDB client per process, created in `create_app()` ([`main.py`][p-main]). Each request borrows a session and returns it when the request ends. Measured: still 2 connections after 130 requests.
- **Test:** none, because this is a property of the structure; checked with the measurement above.

> **TH:** ทุก request ไปที่ `/data` ใน Go สร้าง use case → repository → `gorm.Open` pool ใหม่ทุกครั้งโดยไม่ปิด ทำให้ connection เพิ่มเรื่อย ๆ จนชน limit 100 ของ PostgreSQL (reproduce แล้ว: 30 request ทำให้ connection พุ่งจาก 3 เป็น 33) — แก้โดยสร้าง engine และ MongoDB client เดียวต่อ process ใน `create_app()` แล้วยืม/คืน session ราย request (วัดจริง: ยิง 130 request ยังนิ่งที่ 2 connection)

### 3. The PostgreSQL list reports the wrong total

- **Where in Go:** the total comes from `RowsAffected`, which is the number of rows on the current page ([crudRepository.go#L97-L98][g-rows]). The MongoDB version counts correctly ([#L102][g-mongo-count]).
- **Impact:** `total_data` is never larger than the page size, so `total_page` is at most 1 and clients cannot page through results. Reproduced: with 2 users and `_pageSize=1`, the response said `total_data: 1, total_page: 1`.
- **Fix:** a separate `COUNT(*)` with the same filters.
- **Test:** [`test_crud_users_permissions_and_hidden_user_tokens`][t-api] (3 users with page size 2 give 2 pages)

> **TH:** ฝั่ง PostgreSQL ใน Go เอา `RowsAffected` (จำนวนแถวเฉพาะหน้านั้น) มาใส่เป็น `total_data` ต่างจากฝั่ง MongoDB ที่นับจริง ทำให้ `total_page` ไม่เคยเกิน 1 และแบ่งหน้าไม่ได้ (reproduce แล้ว: มี 2 user แต่ขอ `_pageSize=1` ได้ `total_data: 1, total_page: 1`) — แก้โดย query `COUNT(*)` แยกด้วย filter เดียวกัน

### 4. List filters are ignored

- **Where in Go:** the list handler passes `nil` instead of the parsed query parameters ([crud.go#L77][g-nil-filter]).
- **Impact:** filters such as `?email=...` are silently ignored. Reproduced: filtering on one user's email returned both users.
- **Fix:** query parameters (except `_page` and `_pageSize`) become equality filters on visible columns. Values are type-checked, so `created_at=zzz` returns `400` instead of a database error.
- **Test:** the same API test, and [`test_postgres_crud_coercion.py`][t-coerce]

> **TH:** list handler ใน Go ส่ง `nil` เข้า use case แทน query parameter ที่ parse มา ทำให้ filter อย่าง `?email=...` ถูกเมินเงียบ ๆ (reproduce แล้ว: filter email เดียวแต่ได้กลับมาครบ 2 user) — แก้ให้นำ query parameter (ยกเว้น `_page`/`_pageSize`) มาเป็น equality filter บน column ที่เปิดเผย พร้อมตรวจชนิดข้อมูล (เช่น `created_at=zzz` ตอบ `400` แทน database error)

### 5. The refresh token expires together with the access token

- **Where in Go:** the refresh token's lifetime uses `GOAPP_JWT_ACCESS_EXPIRES` ([JWTAuthentication.go#L79][g-refresh-exp]).
- **Impact:** with the values in Go's `env.template`, the refresh token lives 1 day instead of 2, and `GOAPP_JWT_REFRESH_EXPIRES` is never used.
- **Fix:** refresh tokens use `APP_JWT_REFRESH_EXPIRES`. A refreshed token keeps its original expiry, as in Go.
- **Test:** [`test_jwt_sign_and_parse_access_and_refresh_claims`][t-jwt]

> **TH:** ใน Go ดันเอาค่า `GOAPP_JWT_ACCESS_EXPIRES` มาตั้งอายุ refresh token ทำให้ค่า `GOAPP_JWT_REFRESH_EXPIRES` ไม่เคยถูกใช้ และ refresh token หมดอายุพร้อม access token (1 วันแทนที่จะเป็น 2 วัน) — แก้ให้ใช้ `APP_JWT_REFRESH_EXPIRES` โดยตอน refresh ยังคงวันหมดอายุเดิมเหมือน Go

### 6. Two imports break the dependency rule

- **Where in Go:** the domain layer imports a use case ([application.go#L4][g-app-entity]), and the CRUD use case imports the interface layer ([crudUsecase.go#L6][g-crud-usecase]).
- **Impact:** breaks the rule the template is built on, and the CRUD use case cannot be tested without real repositories.
- **Fix:** the wiring moved to the infrastructure layer, and use cases receive interfaces through their constructor.
- **Test:** [`test_architecture_imports.py`][t-arch]

> **TH:** โครงสร้างต้นฉบับ Go ละเมิดกฎ Clean Architecture เอง 2 จุด คือ `domain` import `usecase` (`application.go`) และ `crudUsecase` import `interface` (`crudRepository`) ทำให้ unit test CRUD use case โดยไม่ต่อ DB จริงไม่ได้ — แก้โดยย้าย wiring ไป `infrastructure` และ inject interface ผ่าน constructor (มี `test_architecture_imports.py` คุมกฎครบทุก layer)

### 7. A duplicate email returns the raw database error

- **Where in Go:** the register handler returns the repository's error text unchanged ([user.go#L67-L76][g-register], [userRepository.go#L35][g-insert]).
- **Impact:** the client sees database details, namely the constraint name and the SQL error code: `ERROR: duplicate key value violates unique constraint "idx_users_email" (SQLSTATE 23505)`.
- **Fix:** the repository raises `DuplicateEmailError`, and the client gets `"email already exists"`. The status stays `500` for compatibility (see [section 3](#3-kept-on-purpose)).
- **Test:** [`test_register_validation_and_duplicate_errors`][t-api]

> **TH:** register handler ใน Go คืน error text ดิบจาก GORM กลับไปที่ client ตรง ๆ ทำให้หลุดชื่อ constraint และ SQLSTATE (`idx_users_email`, `SQLSTATE 23505`) — แก้ให้ repository raise `DuplicateEmailError` และตอบ `"email already exists"` โดยคง status `500` ไว้เพื่อความเข้ากันได้กับ Go

### 8. Two tokens signed in the same second are identical

- **Where in Go:** the claims contain only the user id and timestamps ([JWTAuthentication.go#L58-L65][g-claims]), and golang-jwt v5.0.0 rounds timestamps to `TimePrecision`, which is 1 second by default.
- **Impact:** a refresh within the same second returns the same access token, so the "old" token stays valid. Found while testing this port; the Go code behaves the same way.
- **Fix:** every token gets a random `jti` claim.
- **Test:** [`test_jwt_consecutive_tokens_differ_within_same_second`][t-jwt]

> **TH:** claims ใน Go มีแค่ user id กับ timestamp และ `golang-jwt v5.0.0` ปัดเวลาเป็นวินาที (`TimePrecision` = 1s) ทำให้ถ้า refresh ภายในวินาทีเดียวกันจะได้ token เดิมทุก byte ส่งผลให้ token เก่ายังใช้ได้ต่อ — แก้โดยใส่ random `jti` claim ในทุก token

### 9. Logout reports the wrong error code

- **Where in Go:** an invalid request body on `/users/logout` returns the refresh-token code `users-003` ([user.go#L133][g-logout-code]).
- **Impact:** clients cannot tell a logout error from a refresh error.
- **Fix:** returns `users-004`.
- **Test:** [`test_auth_profile_refresh_and_logout_lifecycle`][t-api]

> **TH:** ใน Go เมื่อ body ของ `/users/logout` ผิดรูปแบบ ดันตอบ `trace_id` เป็น `users-003` (ของ refresh token) แทนที่จะเป็นของ logout ทำให้ client แยก error ไม่ออก — แก้เป็น `users-004`

### 10. The token issuer keeps its spaces (cosmetic)

- **Where in Go:** the result of `strings.Replace` is discarded ([JWTAuthentication.go#L91][g-issuer]).
- **Impact:** the `iss` claim is `golang first api app` instead of the intended `golang-first-api-app`.
- **Fix:** the issuer is the lower-cased app name with spaces replaced by `-`.
- **Test:** [`test_jwt_sign_and_parse_access_and_refresh_claims`][t-jwt]

> **TH:** ใน Go เรียก `strings.Replace` แล้วไม่ได้เก็บค่าที่คืนกลับมา ทำให้ `iss` claim ยังมีช่องว่าง (`golang first api app`) แทนที่จะเป็น `golang-first-api-app` — แก้ให้แปลงเป็นตัวพิมพ์เล็กและแทนช่องว่างด้วย `-` (และ verify `issuer` ตอน decode ด้วย)

### Extra safety checks (not bugs in the original)

> **TH:** ส่วนที่เพิ่มความปลอดภัย ไม่ใช่ bug ของต้นฉบับ: ตรวจชนิดของ token ก่อนถึง database, แปลง error ตอน body ผิดรูปแบบให้เป็น format เดิมของ Go และ error ที่ไม่คาดคิดตอบ 500 โดยไม่หลุดรายละเอียดภายใน

- **Token type check.** In Go, a refresh token sent as a Bearer token is already rejected, because the database lookup compares it with the stored access token ([userRepository.go#L132][g-auth-lookup]). This version also checks the token's `sub` claim (`access-token` or `refresh-token`) before touching the database.
- **Request validation.** Invalid JSON bodies return `400` with the endpoint's usual `trace_id`, instead of FastAPI's default `422` format.
- **Unexpected errors.** Any unhandled exception returns `500 {"trace_id": "error", "message": "internal server error"}`, and the traceback goes to the server log only.

## 3. Kept on purpose

> **TH:** 6 พฤติกรรมที่ตั้งใจคงไว้เหมือน Go เพื่อให้ client เดิมใช้ต่อได้ (แม้จะออกแบบใหม่ได้ดีกว่า):
>
> - คง error code และข้อความเดิม รวมคำสะกดผิด (`middlware-001`, `middlware-002`, `"rotuer not found"`)
> - คงรูปแบบ response เดิม (สำเร็จคืน payload ตรง ๆ / error คืน `{"trace_id", "message"}`)
> - คง `POST /api/v1/users/profile` ตาม Go และเพิ่ม `GET` ใน path เดียวกันให้เรียกสะดวกขึ้น
> - email ซ้ำยังคงตอบ `500` เหมือน Go (ปกติควรเป็น `409 Conflict`)
> - login ได้ทีละ 1 active session ต่อ user (login ใหม่จะแทนที่ token เดิม)
> - hash password ด้วย bcrypt cost 10 เพื่อให้อ่าน password hash เดิมจาก database ของ Go ได้

These follow the Go behaviour so that existing clients keep working, even where I would design it differently:

- **Error codes and messages are unchanged**, including the typos `middlware-001`, `middlware-002` and `"rotuer not found"`.
- **Response shapes are unchanged.** A success returns the payload itself; an error returns `{"trace_id", "message"}`.
- **`POST /api/v1/users/profile`** is the profile route, as in Go. `GET` on the same path was added because it is the more usual method.
- **Duplicate email returns `500`**, as in Go. `409 Conflict` would be more accurate.
- **One active session per user.** Logging in again replaces the previous tokens.
- **Password hashing uses bcrypt with cost 10**, so existing password hashes from the Go database still work.

### Small differences a Go client could notice

> **TH:** 8 จุดต่างเล็กน้อยที่ client ของ Go อาจสังเกตเห็น (ส่วนใหญ่เป็นการแก้ให้ถูกต้องขึ้น):
>
> - `code` ใน data response เป็น `200` (Go ไม่ได้เซ็ตจึงเป็น `0` ตลอด)
> - แถวของ `user-permissions` ใช้ key `id` และ `user_id` (Go คืน `ID`, `UserId` และ object `user` ว่าง ๆ) ส่วน `users` เหมือนเดิม
> - `register` บังคับส่งครบ 4 field ไม่เช่นนั้นตอบ `400` พร้อมชื่อ field ที่ขาด (Go ยอมสร้าง user ด้วยค่าว่าง)
> - `describe` และ `data_schema` แสดงชื่อ column จริง (Go คืนชื่อว่าง `{"name": "", "type": "user-entity"}`)
> - `logout` ที่ body ผิดรูปแบบตอบ `users-004` แทน `users-003` (ข้อ 9)
> - error message ชัดขึ้น: email ซ้ำตอบ `"email already exists"` แทน DB error ดิบ และ login ไม่เจอ email ตอบ `"user not found"` แทน `"record not found"`
> - ย้ายหน้า API docs จาก `/swagger/` ไป `/docs` (สร้างอัตโนมัติโดย FastAPI)
> - เปลี่ยน prefix ของ environment variable จาก `GOAPP_` เป็น `APP_` (ดูรายการครบที่ [API.md](API.md#settings))

Everything else in the API is unchanged. These are the differences:

- **`code` in data responses is `200`.** Go never set it, so it was always `0`.
- **Rows of `user-permissions` use the keys `id` and `user_id`.** Go returned `ID` and `UserId`, because those struct fields had no JSON tags, plus an empty nested `user` object. Rows of `users` are unchanged.
- **Register needs all four fields.** Go created the user even when fields were missing, with empty values, including an empty password. This version returns `400` and names the missing fields.
- **`describe` and `data_schema` list the real columns.** Go returned unnamed fields; for example, `users` was described as a single field `{"name": "", "type": "user-entity"}`.
- **Logout with an invalid body returns `users-004`** instead of `users-003` (issue 9).
- **Some error messages are clearer.** Duplicate email returns `"email already exists"` instead of the raw database error. Login with an unknown email returns `"user not found"` instead of `"record not found"`.
- **API docs moved** from `/swagger/` to `/docs`, generated by FastAPI.
- **Environment variables use the prefix `APP_`** instead of `GOAPP_`. The full list is in [API.md](API.md#settings).

[upstream]: https://github.com/max38/golang-clean-code-architecture/tree/be30c67013a5c4aaa6ab43b31bf33593ffa98a05
[g-registry]: https://github.com/max38/golang-clean-code-architecture/blob/be30c67013a5c4aaa6ab43b31bf33593ffa98a05/src/config/crudModels.go#L11
[g-token-json]: https://github.com/max38/golang-clean-code-architecture/blob/be30c67013a5c4aaa6ab43b31bf33593ffa98a05/src/domain/models/user.go#L33-L34
[g-crud-new]: https://github.com/max38/golang-clean-code-architecture/blob/be30c67013a5c4aaa6ab43b31bf33593ffa98a05/src/interface/handlers/gofiber/modules/crud/crud.go#L38
[g-factory]: https://github.com/max38/golang-clean-code-architecture/blob/be30c67013a5c4aaa6ab43b31bf33593ffa98a05/src/interface/repositories/crud/crudRepository.go#L28
[g-pg-handler]: https://github.com/max38/golang-clean-code-architecture/blob/be30c67013a5c4aaa6ab43b31bf33593ffa98a05/src/interface/repositories/postgres/crud/crudRepository.go#L22
[g-gorm-open]: https://github.com/max38/golang-clean-code-architecture/blob/be30c67013a5c4aaa6ab43b31bf33593ffa98a05/src/infrastructure/database/postgres/connector.go#L30
[g-rows]: https://github.com/max38/golang-clean-code-architecture/blob/be30c67013a5c4aaa6ab43b31bf33593ffa98a05/src/interface/repositories/postgres/crud/crudRepository.go#L97-L98
[g-mongo-count]: https://github.com/max38/golang-clean-code-architecture/blob/be30c67013a5c4aaa6ab43b31bf33593ffa98a05/src/interface/repositories/mongodb/crud/crudRepository.go#L102
[g-nil-filter]: https://github.com/max38/golang-clean-code-architecture/blob/be30c67013a5c4aaa6ab43b31bf33593ffa98a05/src/interface/handlers/gofiber/modules/crud/crud.go#L77
[g-refresh-exp]: https://github.com/max38/golang-clean-code-architecture/blob/be30c67013a5c4aaa6ab43b31bf33593ffa98a05/src/shared/authentication/JWTAuthentication.go#L79
[g-app-entity]: https://github.com/max38/golang-clean-code-architecture/blob/be30c67013a5c4aaa6ab43b31bf33593ffa98a05/src/domain/entities/application.go#L4
[g-crud-usecase]: https://github.com/max38/golang-clean-code-architecture/blob/be30c67013a5c4aaa6ab43b31bf33593ffa98a05/src/usecases/crud/crudUsecase.go#L6
[g-register]: https://github.com/max38/golang-clean-code-architecture/blob/be30c67013a5c4aaa6ab43b31bf33593ffa98a05/src/interface/handlers/gofiber/modules/user/user.go#L67-L76
[g-insert]: https://github.com/max38/golang-clean-code-architecture/blob/be30c67013a5c4aaa6ab43b31bf33593ffa98a05/src/interface/repositories/postgres/user/userRepository.go#L35
[g-claims]: https://github.com/max38/golang-clean-code-architecture/blob/be30c67013a5c4aaa6ab43b31bf33593ffa98a05/src/shared/authentication/JWTAuthentication.go#L58-L65
[g-logout-code]: https://github.com/max38/golang-clean-code-architecture/blob/be30c67013a5c4aaa6ab43b31bf33593ffa98a05/src/interface/handlers/gofiber/modules/user/user.go#L133
[g-issuer]: https://github.com/max38/golang-clean-code-architecture/blob/be30c67013a5c4aaa6ab43b31bf33593ffa98a05/src/shared/authentication/JWTAuthentication.go#L91
[g-auth-lookup]: https://github.com/max38/golang-clean-code-architecture/blob/be30c67013a5c4aaa6ab43b31bf33593ffa98a05/src/interface/repositories/postgres/user/userRepository.go#L132
[p-main]: ../app/infrastructure/fastapi/main.py
[t-api]: ../tests/api/test_api_flow.py
[t-coerce]: ../tests/unit/test_postgres_crud_coercion.py
[t-jwt]: ../tests/unit/test_jwt.py
[t-arch]: ../tests/unit/test_architecture_imports.py
