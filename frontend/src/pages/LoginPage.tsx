import { useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { ApiError } from '../api/client'
import { useAuth } from '../auth/useAuth'
import { StatusBanner } from '../components/StatusBanner'

interface LocationState {
  registeredEmail?: string
  notice?: string
}

export function LoginPage() {
  const { isAuthenticated, login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const state = (location.state as LocationState | null) ?? null

  const [email, setEmail] = useState(state?.registeredEmail ?? '')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<{ message: string; traceId?: string } | null>(null)
  const [submitting, setSubmitting] = useState(false)

  if (isAuthenticated) {
    return <Navigate to="/data" replace />
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setError(null)
    const trimmedEmail = email.trim()
    if (!trimmedEmail || !password) {
      setError({ message: 'Please enter your email and password.' })
      return
    }
    setSubmitting(true)
    try {
      await login({ email: trimmedEmail, password })
      navigate('/data', { replace: true })
    } catch (err) {
      if (err instanceof ApiError) {
        setError({ message: err.message, traceId: err.traceId })
      } else if (err instanceof Error) {
        setError({ message: err.message })
      } else {
        setError({ message: 'Login failed' })
      }
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="auth-layout">
      <section className="card auth-card">
        <h1 className="page-title">Sign In</h1>
        <p className="page-subtitle">
          Authenticate with your FastAPI Clean Architecture account.
        </p>

        {state?.notice ? (
          <StatusBanner variant="empty" message={state.notice} />
        ) : null}

        {error ? (
          <StatusBanner
            variant="error"
            message={error.message}
            detail={error.traceId ? `Trace ID: ${error.traceId}` : undefined}
          />
        ) : null}

        <form className="form-stack" noValidate onSubmit={(e) => void handleSubmit(e)}>
          <div className="field-group">
            <label htmlFor="login-email">Email</label>
            <input
              id="login-email"
              name="email"
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="alice@example.com"
            />
          </div>

          <div className="field-group">
            <label htmlFor="login-password">Password</label>
            <input
              id="login-password"
              name="password"
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter password"
            />
          </div>

          <button type="submit" className="btn btn-primary" disabled={submitting}>
            {submitting ? 'Signing in...' : 'Sign In'}
          </button>
        </form>

        <p className="auth-footer">
          No account yet? <Link to="/register">Register here</Link>
        </p>
      </section>
    </div>
  )
}
