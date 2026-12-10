import { useEffect, useState } from 'react'
import { NavLink, Navigate, Outlet, useNavigate } from 'react-router-dom'
import { apiClient } from '../api/client'
import { useAuth } from '../auth/useAuth'
import type { MonitorInfo } from '../types/api'

export function ProtectedLayout() {
  const { isAuthenticated, user, logout } = useAuth()
  const navigate = useNavigate()
  const [monitor, setMonitor] = useState<MonitorInfo | null>(null)
  const [loggingOut, setLoggingOut] = useState(false)

  useEffect(() => {
    if (!isAuthenticated) {
      return
    }
    let active = true
    apiClient
      .getMonitor()
      .then((info) => {
        if (active) {
          setMonitor(info)
        }
      })
      .catch(() => {
        // Non-fatal: header falls back to default brand label.
      })
    return () => {
      active = false
    }
  }, [isAuthenticated])

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />
  }

  const handleLogout = async () => {
    setLoggingOut(true)
    try {
      await logout()
      navigate('/login', { replace: true })
    } finally {
      setLoggingOut(false)
    }
  }

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="header-brand">
          <span className="brand-title">
            {monitor ? monitor.name : 'Clean Architecture API'}
          </span>
          {monitor ? (
            <span className="badge badge-version">v{monitor.version}</span>
          ) : null}
        </div>

        <nav className="header-nav" aria-label="Main navigation">
          <NavLink
            to="/data"
            className={({ isActive }) =>
              `nav-link ${isActive ? 'nav-link-active' : ''}`
            }
          >
            Data Browser
          </NavLink>
          <NavLink
            to="/profile"
            className={({ isActive }) =>
              `nav-link ${isActive ? 'nav-link-active' : ''}`
            }
          >
            Profile
          </NavLink>
        </nav>

        <div className="header-user">
          <span className="user-email" title={user?.email}>
            {user?.email}
          </span>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => void handleLogout()}
            disabled={loggingOut}
          >
            {loggingOut ? 'Logging out...' : 'Logout'}
          </button>
        </div>
      </header>

      <main className="app-main">
        <Outlet />
      </main>
    </div>
  )
}
