import { useState, type FormEvent } from 'react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { ApiError } from '../api/client'
import { useAuth } from '../auth/useAuth'
import { StatusBanner } from '../components/StatusBanner'

export function RegisterPage() {
  const { isAuthenticated, register } = useAuth()
  const navigate = useNavigate()

  const [email, setEmail] = useState('')
  const [firstName, setFirstName] = useState('')
  const [lastName, setLastName] = useState('')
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
    const trimmedFirstName = firstName.trim()
    const trimmedLastName = lastName.trim()
    if (!trimmedEmail || !trimmedFirstName || !trimmedLastName || !password) {
      setError({ message: 'Please fill in all required fields.' })
      return
    }
    setSubmitting(true)
    try {
      const created = await register({
        email: trimmedEmail,
        password,
        first_name: trimmedFirstName,
        last_name: trimmedLastName,
      })
      navigate('/login', {
        replace: true,
        state: {
          registeredEmail: created.email,
          notice: 'Account created successfully. Please sign in.',
        },
      })
    } catch (err) {
      if (err instanceof ApiError) {
        setError({ message: err.message, traceId: err.traceId })
      } else if (err instanceof Error) {
        setError({ message: err.message })
      } else {
        setError({ message: 'Registration failed' })
      }
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="auth-layout">
      <section className="card auth-card">
        <h1 className="page-title">Create Account</h1>
        <p className="page-subtitle">
          Register a new user via <code>POST /api/v1/users/register</code>.
        </p>

        {error ? (
          <StatusBanner
            variant="error"
            message={error.message}
            detail={error.traceId ? `Trace ID: ${error.traceId}` : undefined}
          />
        ) : null}

        <form className="form-stack" noValidate onSubmit={(e) => void handleSubmit(e)}>
          <div className="field-group">
            <label htmlFor="register-email">Email</label>
            <input
              id="register-email"
              name="email"
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="alice@example.com"
            />
          </div>

          <div className="field-row">
            <div className="field-group">
              <label htmlFor="register-first-name">First Name</label>
              <input
                id="register-first-name"
                name="first_name"
                type="text"
                required
                value={firstName}
                onChange={(e) => setFirstName(e.target.value)}
                placeholder="Alice"
              />
            </div>

            <div className="field-group">
              <label htmlFor="register-last-name">Last Name</label>
              <input
                id="register-last-name"
                name="last_name"
                type="text"
                required
                value={lastName}
                onChange={(e) => setLastName(e.target.value)}
                placeholder="Dev"
              />
            </div>
          </div>

          <div className="field-group">
            <label htmlFor="register-password">Password</label>
            <input
              id="register-password"
              name="password"
              type="password"
              autoComplete="new-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Choose a password"
            />
          </div>

          <button type="submit" className="btn btn-primary" disabled={submitting}>
            {submitting ? 'Creating account...' : 'Register'}
          </button>
        </form>

        <p className="auth-footer">
          Already registered? <Link to="/login">Sign in</Link>
        </p>
      </section>
    </div>
  )
}
