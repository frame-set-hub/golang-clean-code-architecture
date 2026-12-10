import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, apiClient, setAuthExpiredHandler } from '../api/client'
import { getSession, setSession } from '../auth/session'
import type { UserEntity } from '../types/api'

const sampleUser: UserEntity = {
  id: 1,
  email: 'alice@example.com',
  first_name: 'Alice',
  last_name: 'Dev',
  created_at: '2026-12-09T10:00:00Z',
  updated_at: '2026-12-09T10:00:00Z',
}

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

describe('apiClient', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    setAuthExpiredHandler(null)
  })

  it('attaches Bearer token on protected endpoints', async () => {
    setSession({
      user: sampleUser,
      access: 'access-1',
      refresh: 'refresh-1',
    })

    const fetchMock = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(jsonResponse(200, sampleUser))
    vi.stubGlobal('fetch', fetchMock)

    const result = await apiClient.getProfile()

    expect(result.email).toBe('alice@example.com')
    expect(fetchMock).toHaveBeenCalledTimes(1)
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/v1/users/profile')
    const headers = init?.headers as Headers
    expect(headers.get('Authorization')).toBe('Bearer access-1')
  })

  it('refreshes once on 401 and retries original request', async () => {
    setSession({
      user: sampleUser,
      access: 'expired-access',
      refresh: 'valid-refresh',
    })

    const fetchMock = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(
        jsonResponse(401, {
          trace_id: 'middlware-002',
          message: 'token had expired',
        }),
      )
      .mockResolvedValueOnce(
        jsonResponse(200, {
          user: sampleUser,
          token: { access: 'new-access', refresh: 'new-refresh' },
        }),
      )
      .mockResolvedValueOnce(jsonResponse(200, sampleUser))
    vi.stubGlobal('fetch', fetchMock)

    const profile = await apiClient.getProfile()

    expect(profile.id).toBe(1)
    expect(fetchMock).toHaveBeenCalledTimes(3)
    expect(fetchMock.mock.calls[1][0]).toBe('/api/v1/users/refresh-token')
    expect((fetchMock.mock.calls[2][1]?.headers as Headers).get('Authorization')).toBe(
      'Bearer new-access',
    )
    expect(getSession().access).toBe('new-access')
    expect(getSession().refresh).toBe('new-refresh')
  })

  it('clears session and invokes auth expired handler when refresh fails', async () => {
    setSession({
      user: sampleUser,
      access: 'expired-access',
      refresh: 'revoked-refresh',
    })

    const onExpired = vi.fn()
    setAuthExpiredHandler(onExpired)

    const fetchMock = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(
        jsonResponse(401, {
          trace_id: 'middlware-002',
          message: 'token had expired',
        }),
      )
      .mockResolvedValueOnce(
        jsonResponse(400, {
          trace_id: 'users-003',
          message: 'user token not found',
        }),
      )
    vi.stubGlobal('fetch', fetchMock)

    await expect(apiClient.getProfile()).rejects.toMatchObject({
      status: 400,
      traceId: 'users-003',
      message: 'user token not found',
    } satisfies Partial<ApiError>)

    expect(onExpired).toHaveBeenCalledTimes(1)
    expect(getSession()).toEqual({ user: null, access: null, refresh: null })
  })

  it('reuses rotated token without refreshing twice when concurrent 401 resolves after refresh', async () => {
    setSession({
      user: sampleUser,
      access: 'expired-access',
      refresh: 'valid-refresh',
    })

    let resolveReq2Initial!: (res: Response) => void
    const req2InitialPromise = new Promise<Response>((resolve) => {
      resolveReq2Initial = resolve
    })

    let profileCallCount = 0
    let refreshCalls = 0

    const fetchMock = vi.fn<typeof fetch>().mockImplementation(async (input) => {
      const url = String(input)
      if (url === '/api/v1/users/refresh-token') {
        refreshCalls += 1
        return jsonResponse(200, {
          user: sampleUser,
          token: { access: 'new-access', refresh: 'new-refresh' },
        })
      }
      profileCallCount += 1
      if (profileCallCount === 1) {
        return jsonResponse(401, {
          trace_id: 'middlware-002',
          message: 'token had expired',
        })
      }
      if (profileCallCount === 2) {
        return req2InitialPromise
      }
      return jsonResponse(200, sampleUser)
    })
    vi.stubGlobal('fetch', fetchMock)

    const p1 = apiClient.getProfile()
    const p2 = apiClient.getProfile()

    const r1 = await p1
    expect(r1.email).toBe('alice@example.com')
    expect(refreshCalls).toBe(1)

    resolveReq2Initial(
      jsonResponse(401, {
        trace_id: 'middlware-002',
        message: 'token had expired',
      }),
    )

    const r2 = await p2
    expect(r2.email).toBe('alice@example.com')
    expect(refreshCalls).toBe(1)
    expect(fetchMock).toHaveBeenCalledTimes(5)
    expect((fetchMock.mock.calls[4][1]?.headers as Headers).get('Authorization')).toBe(
      'Bearer new-access',
    )
  })
})
