import { useCallback, useEffect, useState } from 'react'
import { ApiError, apiClient } from '../api/client'
import { useAuth } from '../auth/useAuth'
import { StatusBanner } from '../components/StatusBanner'
import type { UserEntity } from '../types/api'
import { formatDateTime } from '../utils/format'

export function ProfilePage() {
  const { updateUser } = useAuth()
  const [profile, setProfile] = useState<UserEntity | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<{ message: string; traceId?: string } | null>(null)

  const loadProfile = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const data = await apiClient.getProfile()
      setProfile(data)
      updateUser(data)
    } catch (err) {
      if (err instanceof ApiError) {
        setError({ message: err.message, traceId: err.traceId })
      } else if (err instanceof Error) {
        setError({ message: err.message })
      } else {
        setError({ message: 'Failed to load profile' })
      }
    } finally {
      setLoading(false)
    }
  }, [updateUser])

  useEffect(() => {
    void loadProfile()
  }, [loadProfile])

  return (
    <section className="card">
      <div className="section-header">
        <div>
          <h1 className="page-title">User Profile</h1>
          <p className="page-subtitle">
            Fetched live from <code>POST /api/v1/users/profile</code>
          </p>
        </div>
        <button
          type="button"
          className="btn btn-secondary"
          onClick={() => void loadProfile()}
          disabled={loading}
        >
          Refresh
        </button>
      </div>

      {loading ? <StatusBanner variant="loading" message="Loading profile..." /> : null}

      {error ? (
        <StatusBanner
          variant="error"
          message={error.message}
          detail={error.traceId ? `Trace ID: ${error.traceId}` : undefined}
          action={
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => void loadProfile()}
            >
              Retry
            </button>
          }
        />
      ) : null}

      {!loading && !error && !profile ? (
        <StatusBanner variant="empty" message="No profile data returned." />
      ) : null}

      {profile ? (
        <dl className="detail-grid">
          <div className="detail-item">
            <dt>ID</dt>
            <dd>{profile.id}</dd>
          </div>
          <div className="detail-item">
            <dt>Email</dt>
            <dd>{profile.email}</dd>
          </div>
          <div className="detail-item">
            <dt>First Name</dt>
            <dd>{profile.first_name}</dd>
          </div>
          <div className="detail-item">
            <dt>Last Name</dt>
            <dd>{profile.last_name}</dd>
          </div>
          <div className="detail-item">
            <dt>Created At</dt>
            <dd>{formatDateTime(profile.created_at)}</dd>
          </div>
          <div className="detail-item">
            <dt>Updated At</dt>
            <dd>{formatDateTime(profile.updated_at)}</dd>
          </div>
        </dl>
      ) : null}
    </section>
  )
}
