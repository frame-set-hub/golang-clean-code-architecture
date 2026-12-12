import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { AppRoutes } from '../App'
import { getSession, setSession } from '../auth/session'

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

const alice = {
  id: 1,
  email: 'alice@example.com',
  first_name: 'Alice',
  last_name: 'Dev',
  created_at: '2026-12-09T10:00:00Z',
  updated_at: '2026-12-09T10:00:00Z',
}

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AppRoutes />
    </MemoryRouter>,
  )
}

describe('auth flow', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
  })

  it('redirects to the login page when a protected page is opened without a session', async () => {
    const fetchMock = vi.fn<typeof fetch>()
    vi.stubGlobal('fetch', fetchMock)

    renderAt('/profile')

    expect(await screen.findByRole('button', { name: /sign in/i })).toBeInTheDocument()
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('registers a user, then opens the login page with the email filled in', async () => {
    const fetchMock = vi.fn<typeof fetch>().mockResolvedValueOnce(jsonResponse(201, alice))
    vi.stubGlobal('fetch', fetchMock)

    const user = userEvent.setup()
    renderAt('/register')

    await user.type(screen.getByLabelText(/email/i), 'alice@example.com')
    await user.type(screen.getByLabelText(/first name/i), 'Alice')
    await user.type(screen.getByLabelText(/last name/i), 'Dev')
    await user.type(screen.getByLabelText(/password/i), 'secret123')
    await user.click(screen.getByRole('button', { name: /register/i }))

    expect(await screen.findByText(/account created successfully/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/email/i)).toHaveValue('alice@example.com')

    const [url, init] = fetchMock.mock.calls[0]
    expect(String(url)).toMatch(/\/users\/register$/)
    expect(init?.method).toBe('POST')
    expect(JSON.parse(String(init?.body))).toEqual({
      email: 'alice@example.com',
      password: 'secret123',
      first_name: 'Alice',
      last_name: 'Dev',
    })
  })

  it('logs out: revokes the refresh token on the server and clears the local session', async () => {
    setSession({ user: alice, access: 'acc-1', refresh: 'ref-1' })
    const fetchMock = vi.fn<typeof fetch>().mockImplementation(async (input) => {
      const url = String(input)
      if (url.endsWith('/users/logout')) return jsonResponse(200, null)
      if (url.endsWith('/users/profile')) return jsonResponse(200, alice)
      return jsonResponse(200, { name: 'TEST APP', version: '0.0.1' })
    })
    vi.stubGlobal('fetch', fetchMock)

    const user = userEvent.setup()
    renderAt('/profile')

    await user.click(await screen.findByRole('button', { name: /logout/i }))

    expect(await screen.findByRole('button', { name: /sign in/i })).toBeInTheDocument()
    const logoutCall = fetchMock.mock.calls.find(([input]) => String(input).endsWith('/users/logout'))
    expect(logoutCall).toBeDefined()
    expect(JSON.parse(String(logoutCall?.[1]?.body))).toEqual({ refresh_token: 'ref-1' })
    expect(getSession().access).toBeNull()
    expect(localStorage.getItem('clean_arch_auth_session')).toBeNull()
  })

  it('shows inline validation errors on empty fields and invalid email without silent browser blocking', async () => {
    const fetchMock = vi.fn<typeof fetch>().mockResolvedValueOnce(
      jsonResponse(400, {
        trace_id: 'users-001',
        message: 'email pattern is invalid',
      }),
    )
    vi.stubGlobal('fetch', fetchMock)

    const user = userEvent.setup()
    renderAt('/register')

    await user.click(screen.getByRole('button', { name: /register/i }))
    expect(await screen.findByRole('alert')).toHaveTextContent(
      /please fill in all required fields/i,
    )
    expect(fetchMock).not.toHaveBeenCalled()

    await user.type(screen.getByLabelText(/email/i), 'frame')
    await user.type(screen.getByLabelText(/first name/i), 'Frame')
    await user.type(screen.getByLabelText(/last name/i), 'Dev')
    await user.type(screen.getByLabelText(/password/i), 'secret123')
    await user.click(screen.getByRole('button', { name: /register/i }))

    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('email pattern is invalid')
    expect(alert).toHaveTextContent('users-001')
  })
})
