# Frontend (bonus)

A small React app on top of the API: register, log in, view your profile, and browse the data exposed by the generic CRUD endpoints.

> **สรุปสั้น (TH):** web app ขนาดเล็กที่ต่อกับ API: สมัคร, login, ดู profile และเปิดดูข้อมูลผ่าน generic CRUD endpoint เขียนด้วย React + TypeScript มี test 14 ตัว และ refresh token ให้อัตโนมัติเมื่อ access token หมดอายุ

## Run

> **TH:** วิธีที่ง่ายที่สุดคือ `docker compose up --build` ที่ root แล้วเปิด http://localhost:8080 ถ้าจะ dev ให้ run API ที่ port 3000 ก่อน แล้ว run `npm run dev`

With the whole stack: `docker compose up --build` from the repository root, then open http://localhost:8080.

For development, start the API on port 3000 first (see the root [README](../README.md#local-development)), then:

```bash
cd frontend
npm ci
npm run dev        # http://localhost:5173, /api is proxied to http://127.0.0.1:3000
```

Checks: `npm run typecheck`, `npm run lint`, `npm test` (14 tests), `npm run build`.

## Why this stack

> **TH:** เลือก React + Vite + TypeScript เพราะ backend เป็น API ที่ใช้ Bearer token อยู่แล้ว ทำเป็น app ฝั่ง client อย่างเดียวก็พอ ไม่ต้องมี server ตัวที่สองแบบ Next.js หรือ Django template ตอน build ได้เป็น static file ที่ให้ nginx serve และส่งต่อ `/api/` ไปที่ backend

**React 18 + Vite + TypeScript**, with `react-router-dom` and a plain `fetch` wrapper. No UI library.

- The backend is an API secured with Bearer tokens, so a client-side app is enough. Server-side rendering (Next.js) or Django templates would add a second server for no gain.
- The production build is static files served by `nginx:alpine`, which also proxies `/api/` to the backend. Same origin, so no CORS setup is needed in production.
- Vite keeps the tooling small: `npm run dev`, `npm run build`, `npm test`.

## How it works

> **TH:** การเรียก API ทั้งหมดอยู่ที่ `src/api/client.ts` จุดเดียว: ใส่ token ให้อัตโนมัติ และถ้าเจอ `401` จะ refresh token หนึ่งครั้งแล้วลองใหม่ หน้า data browser สร้าง column จาก schema ที่ API ส่งมา จึงไม่ต้องทำหน้าใหม่เมื่อเพิ่ม model

- **[`src/api/client.ts`](src/api/client.ts)**: one place for all API calls. It adds the Bearer token, and on a `401` it calls `/users/refresh-token` once, then retries the original request. Parallel requests share the same refresh. If the refresh fails, the session is cleared and the user returns to the login page.
- **[`src/auth/`](src/auth)**: the session (user + tokens) and a React context that pages use.
- **[`src/pages/DataBrowserPage.tsx`](src/pages/DataBrowserPage.tsx)**: builds the table columns and filter inputs from the `data_schema` the API returns, so a new backend model shows up without a new screen.

```text
frontend/
├── Dockerfile          Node 22 build stage, then nginx:alpine
├── nginx.conf          serves the app, proxies /api/ to the api container
├── vite.config.ts      dev server on :5173 with /api proxy
└── src/
    ├── api/client.ts   fetch wrapper: Bearer token, refresh-and-retry on 401
    ├── auth/           session store and AuthContext
    ├── components/     ProtectedLayout (header, logout), StatusBanner
    ├── pages/          Login, Register, Profile, DataBrowser, DataDetail
    ├── types/api.ts    TypeScript types matching the API
    ├── utils/format.ts date and value formatting
    └── test/           Vitest + Testing Library (14 tests)
```

## Tests

> **TH:** test 14 ตัวครอบคลุม logic สำคัญของฝั่ง frontend: refresh token แล้วลองใหม่, login, register, ถูกพากลับไปหน้า login เมื่อยังไม่ได้ login, logout และ data browser ทุกตัว mock `fetch` จึงไม่ต้อง run backend

| File | What it checks |
|---|---|
| [`apiClient.test.ts`](src/test/apiClient.test.ts) | Adds the Bearer token; on `401` refreshes once and retries (including concurrent `401`s); clears the session when the refresh fails |
| [`LoginPage.test.tsx`](src/test/LoginPage.test.tsx) | Inline validation for empty fields; shows the backend's error message and `trace_id` (including non-email input); goes to the data browser after login |
| [`AuthFlow.test.tsx`](src/test/AuthFlow.test.tsx) | Protected pages redirect to login without a session; inline validation and invalid-email backend errors on register; register then login with the email filled in; logout revokes the refresh token and clears the session |
| [`DataBrowserPage.test.tsx`](src/test/DataBrowserPage.test.tsx) | Builds the table columns from `data_schema.fields`; pagination; resets page/filters across history navigation and ignores stale responses |

All tests mock `fetch`, so they run without the backend.

## Trade-off: where tokens are stored

> **TH:** ตอนนี้เก็บ token ไว้ใน memory และ `localStorage` เพื่อให้ refresh หน้าแล้วยัง login อยู่ ถ้าขึ้น production จะย้าย refresh token ไปไว้ใน cookie แบบ `HttpOnly` เพื่อไม่ให้ JavaScript (และช่องโหว่ XSS) อ่านได้ แลกกับต้องเพิ่มการป้องกัน CSRF

Tokens are kept in memory and in `localStorage`, so a page reload keeps you logged in. This fits the backend, which expects `Authorization: Bearer` headers. For production I would move the refresh token to an `HttpOnly; Secure; SameSite` cookie set by the backend: JavaScript (and therefore an XSS bug) could no longer read it, at the cost of adding CSRF protection.
