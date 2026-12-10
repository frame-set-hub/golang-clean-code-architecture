import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes, useNavigate } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { AuthProvider } from '../auth/AuthContext'
import { setSession } from '../auth/session'
import { DataBrowserPage } from '../pages/DataBrowserPage'
import type { DataListResponse } from '../types/api'

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

const schema = {
  type: 'record',
  name: 'user-model',
  fields: [
    { name: 'id', type: 'int' },
    { name: 'email', type: 'string' },
    { name: 'first_name', type: 'string' },
    { name: 'created_at', type: 'datetime' },
  ],
}

const page1Payload: DataListResponse = {
  code: 200,
  data: [
    {
      id: 1,
      email: 'u1@example.com',
      first_name: 'Alice',
      created_at: '2026-12-09T10:00:00Z',
    },
  ],
  page: 1,
  page_size: 10,
  total_page: 2,
  total_data: 2,
  message: '',
  data_schema: schema,
}

const page2Payload: DataListResponse = {
  code: 200,
  data: [
    {
      id: 2,
      email: 'u2@example.com',
      first_name: 'Bob',
      created_at: '2026-12-09T11:00:00Z',
    },
  ],
  page: 2,
  page_size: 10,
  total_page: 2,
  total_data: 2,
  message: '',
  data_schema: schema,
}

const permissionsPayload: DataListResponse = {
  code: 200,
  data: [
    {
      id: 1,
      user_id: 1,
      permission: 'admin',
      updated_at: '2026-12-09T10:00:00Z',
    },
  ],
  page: 1,
  page_size: 10,
  total_page: 1,
  total_data: 1,
  message: '',
  data_schema: {
    type: 'record',
    name: 'user-permission-model',
    fields: [
      { name: 'id', type: 'int' },
      { name: 'user_id', type: 'int' },
      { name: 'permission', type: 'string' },
      { name: 'updated_at', type: 'datetime' },
    ],
  },
}

function HistoryBackButton() {
  const navigate = useNavigate()
  return (
    <button type="button" onClick={() => navigate(-1)}>
      History Back
    </button>
  )
}

describe('DataBrowserPage', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    setSession({
      user: {
        id: 1,
        email: 'u1@example.com',
        first_name: 'Alice',
        last_name: 'One',
        created_at: '2026-12-09T10:00:00Z',
        updated_at: '2026-12-09T10:00:00Z',
      },
      access: 'acc-1',
      refresh: 'ref-1',
    })
  })

  it('renders columns from data_schema.fields and paginates', async () => {
    const fetchMock = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(jsonResponse(200, page1Payload))
      .mockResolvedValueOnce(jsonResponse(200, page2Payload))
    vi.stubGlobal('fetch', fetchMock)

    const user = userEvent.setup()
    render(
      <MemoryRouter initialEntries={['/data/users']}>
        <AuthProvider>
          <Routes>
            <Route path="/data/:slug" element={<DataBrowserPage />} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>,
    )

    expect(await screen.findByText('u1@example.com')).toBeInTheDocument()
    expect(screen.getByRole('columnheader', { name: /email/i })).toBeInTheDocument()
    expect(screen.getByRole('columnheader', { name: /first_name/i })).toBeInTheDocument()
    expect(screen.getByRole('columnheader', { name: /created_at/i })).toBeInTheDocument()

    const nextButton = screen.getByRole('button', { name: /next/i })
    expect(nextButton).toBeEnabled()
    await user.click(nextButton)

    await waitFor(() => {
      expect(screen.getByText('u2@example.com')).toBeInTheDocument()
    })
    expect(fetchMock.mock.calls[1][0]).toContain('/api/v1/data/users/?_page=2&_pageSize=10')
  })

  it('resets page and filters when navigating between slugs via browser history', async () => {
    const fetchMock = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(jsonResponse(200, page1Payload))
      .mockResolvedValueOnce(jsonResponse(200, page1Payload))
      .mockResolvedValueOnce(jsonResponse(200, page2Payload))
      .mockResolvedValueOnce(jsonResponse(200, permissionsPayload))
    vi.stubGlobal('fetch', fetchMock)

    const user = userEvent.setup()
    render(
      <MemoryRouter initialEntries={['/data/user-permissions', '/data/users']} initialIndex={1}>
        <AuthProvider>
          <HistoryBackButton />
          <Routes>
            <Route path="/data/:slug" element={<DataBrowserPage />} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>,
    )

    expect(await screen.findByText('u1@example.com')).toBeInTheDocument()

    // Apply a filter on /data/users
    await user.type(screen.getByLabelText(/email/i), 'u1@example.com')
    await user.click(screen.getByRole('button', { name: /apply filters/i }))
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledTimes(2)
    })
    expect(String(fetchMock.mock.calls[1][0])).toContain('email=u1%40example.com')

    // Paginate to page 2
    await user.click(screen.getByRole('button', { name: /next/i }))
    expect(await screen.findByText('u2@example.com')).toBeInTheDocument()
    expect(String(fetchMock.mock.calls[2][0])).toContain('_page=2')

    // Navigate via history back to /data/user-permissions
    await user.click(screen.getByRole('button', { name: /history back/i }))
    expect(await screen.findByText('admin')).toBeInTheDocument()

    const permCallUrl = String(fetchMock.mock.calls[3][0])
    expect(permCallUrl).toContain('/api/v1/data/user-permissions/?_page=1&_pageSize=10')
    expect(permCallUrl).not.toContain('email=')
  })

  it('ignores stale responses when slug changes before an earlier request resolves', async () => {
    let resolveSlowUsers!: (res: Response) => void
    const slowUsersPromise = new Promise<Response>((resolve) => {
      resolveSlowUsers = resolve
    })

    const fetchMock = vi.fn<typeof fetch>().mockImplementation(async (input) => {
      const url = String(input)
      if (url.includes('/api/v1/data/users/')) {
        return slowUsersPromise
      }
      return jsonResponse(200, permissionsPayload)
    })
    vi.stubGlobal('fetch', fetchMock)

    const user = userEvent.setup()
    render(
      <MemoryRouter initialEntries={['/data/users']}>
        <AuthProvider>
          <Routes>
            <Route path="/data/:slug" element={<DataBrowserPage />} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>,
    )

    // Switch slug while /data/users is still pending
    await user.selectOptions(screen.getByLabelText(/model/i), 'user-permissions')
    expect(await screen.findByText('admin')).toBeInTheDocument()

    // Now resolve the older slow /data/users request
    resolveSlowUsers(jsonResponse(200, page1Payload))
    await waitFor(() => {
      expect(screen.getByText('admin')).toBeInTheDocument()
      expect(screen.queryByText('u1@example.com')).not.toBeInTheDocument()
    })
  })
})
