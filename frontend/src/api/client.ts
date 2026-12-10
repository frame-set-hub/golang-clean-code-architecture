import { clearSession, getSession, setSession } from '../auth/session'
import type {
  ApiErrorPayload,
  AvroSchema,
  DataListResponse,
  DataResponse,
  LoginPayload,
  LoginResponse,
  MonitorInfo,
  RegisterPayload,
  UserEntity,
} from '../types/api'

export class ApiError extends Error {
  readonly status: number
  readonly traceId: string

  constructor(status: number, traceId: string, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.traceId = traceId
  }
}

type AuthExpiredHandler = () => void

let customAuthExpiredHandler: AuthExpiredHandler | null = null
let activeRefreshPromise: Promise<LoginResponse> | null = null

export function setAuthExpiredHandler(handler: AuthExpiredHandler | null): void {
  customAuthExpiredHandler = handler
}

function handleAuthExpired(): void {
  clearSession()
  if (customAuthExpiredHandler) {
    customAuthExpiredHandler()
    return
  }
  if (typeof window !== 'undefined' && window.location.pathname !== '/login') {
    window.history.replaceState({}, '', '/login')
    window.dispatchEvent(new PopStateEvent('popstate'))
  }
}

function getBaseUrl(): string {
  const configured = import.meta.env.VITE_API_BASE_URL
  const base = configured && configured.trim() ? configured.trim() : '/api/v1'
  return base.replace(/\/+$/, '')
}

async function parseBodySafe(res: Response): Promise<unknown> {
  const text = await res.text()
  if (!text) {
    return null
  }
  try {
    return JSON.parse(text) as unknown
  } catch {
    return { message: text }
  }
}

function toApiError(res: Response, body: unknown): ApiError {
  const payload =
    body && typeof body === 'object' ? (body as ApiErrorPayload) : undefined
  const traceId = payload?.trace_id ?? 'error'
  const message = payload?.message ?? (res.statusText || `HTTP ${res.status}`)
  return new ApiError(res.status, traceId, message)
}

async function performRefresh(refreshTokenValue: string): Promise<LoginResponse> {
  if (activeRefreshPromise) {
    return activeRefreshPromise
  }

  activeRefreshPromise = (async () => {
    const res = await fetch(`${getBaseUrl()}/users/refresh-token`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: refreshTokenValue }),
    })
    const body = await parseBodySafe(res)
    if (!res.ok) {
      throw toApiError(res, body)
    }
    const loginRes = body as LoginResponse
    setSession({
      user: loginRes.user,
      access: loginRes.token.access,
      refresh: loginRes.token.refresh,
    })
    return loginRes
  })().finally(() => {
    activeRefreshPromise = null
  })

  return activeRefreshPromise
}

interface RequestOptions extends RequestInit {
  auth?: boolean
  retried?: boolean
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { auth = false, retried = false, headers: initHeaders, ...rest } = options
  const headers = new Headers(initHeaders)
  if (!headers.has('Content-Type') && rest.body !== undefined) {
    headers.set('Content-Type', 'application/json')
  }

  const sentAccess = auth ? getSession().access : null
  if (sentAccess) {
    headers.set('Authorization', `Bearer ${sentAccess}`)
  }

  const res = await fetch(`${getBaseUrl()}${path}`, {
    ...rest,
    headers,
  })
  const body = await parseBodySafe(res)

  if (res.status === 401 && auth && !retried) {
    const { access: currentAccess, refresh } = getSession()
    if (currentAccess && currentAccess !== sentAccess) {
      return request<T>(path, { ...options, retried: true })
    }
    if (!refresh) {
      handleAuthExpired()
      throw toApiError(res, body)
    }

    try {
      await performRefresh(refresh)
    } catch (refreshErr) {
      handleAuthExpired()
      throw refreshErr instanceof ApiError ? refreshErr : toApiError(res, body)
    }

    return request<T>(path, { ...options, retried: true })
  }

  if (!res.ok) {
    throw toApiError(res, body)
  }

  return body as T
}

export const apiClient = {
  getMonitor(): Promise<MonitorInfo> {
    return request<MonitorInfo>('/', { method: 'GET', auth: false })
  },

  register(payload: RegisterPayload): Promise<UserEntity> {
    return request<UserEntity>('/users/register', {
      method: 'POST',
      auth: false,
      body: JSON.stringify(payload),
    })
  },

  login(payload: LoginPayload): Promise<LoginResponse> {
    return request<LoginResponse>('/users/login', {
      method: 'POST',
      auth: false,
      body: JSON.stringify(payload),
    })
  },

  refreshToken(refreshTokenValue: string): Promise<LoginResponse> {
    return performRefresh(refreshTokenValue)
  },

  logout(refreshTokenValue: string): Promise<null> {
    return request<null>('/users/logout', {
      method: 'POST',
      auth: false,
      body: JSON.stringify({ refresh_token: refreshTokenValue }),
    })
  },

  getProfile(): Promise<UserEntity> {
    return request<UserEntity>('/users/profile', {
      method: 'POST',
      auth: true,
    })
  },

  describeModel(slug: string): Promise<AvroSchema> {
    return request<AvroSchema>(`/data/${encodeURIComponent(slug)}/describe`, {
      method: 'GET',
      auth: true,
    })
  },

  listData(
    slug: string,
    params: { page: number; pageSize: number; filters?: Record<string, string> },
  ): Promise<DataListResponse> {
    const query = new URLSearchParams()
    query.set('_page', String(params.page))
    query.set('_pageSize', String(params.pageSize))
    if (params.filters) {
      for (const [key, value] of Object.entries(params.filters)) {
        const trimmed = value.trim()
        if (trimmed) {
          query.set(key, trimmed)
        }
      }
    }
    return request<DataListResponse>(
      `/data/${encodeURIComponent(slug)}/?${query.toString()}`,
      { method: 'GET', auth: true },
    )
  },

  getDetail(slug: string, id: string): Promise<DataResponse> {
    return request<DataResponse>(
      `/data/${encodeURIComponent(slug)}/${encodeURIComponent(id)}`,
      { method: 'GET', auth: true },
    )
  },
}
