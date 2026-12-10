import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { useNavigate } from 'react-router-dom'
import { apiClient, setAuthExpiredHandler } from '../api/client'
import type { LoginPayload, LoginResponse, RegisterPayload, UserEntity } from '../types/api'
import {
  clearSession,
  getSession,
  setSession,
  subscribeSession,
  type SessionState,
} from './session'
import { AuthContext } from './useAuth'

export function AuthProvider({ children }: { children: ReactNode }) {
  const navigate = useNavigate()
  const [session, setLocalSession] = useState<SessionState>(() => getSession())

  useEffect(() => {
    const unsubscribe = subscribeSession((next) => {
      setLocalSession(next)
    })
    setAuthExpiredHandler(() => {
      navigate('/login', { replace: true })
    })
    return () => {
      unsubscribe()
      setAuthExpiredHandler(null)
    }
  }, [navigate])

  const login = useCallback(async (payload: LoginPayload): Promise<LoginResponse> => {
    const res = await apiClient.login(payload)
    setSession({
      user: res.user,
      access: res.token.access,
      refresh: res.token.refresh,
    })
    return res
  }, [])

  const register = useCallback(async (payload: RegisterPayload): Promise<UserEntity> => {
    return apiClient.register(payload)
  }, [])

  const logout = useCallback(async (): Promise<void> => {
    const refresh = getSession().refresh
    try {
      if (refresh) {
        await apiClient.logout(refresh)
      }
    } catch {
      // Clear local session even if server-side token was already revoked.
    } finally {
      clearSession()
    }
  }, [])

  const updateUser = useCallback((user: UserEntity): void => {
    const current = getSession()
    setSession({
      user,
      access: current.access,
      refresh: current.refresh,
    })
  }, [])

  const value = useMemo(
    () => ({
      user: session.user,
      accessToken: session.access,
      refreshToken: session.refresh,
      isAuthenticated: Boolean(session.access && session.user),
      login,
      register,
      logout,
      updateUser,
    }),
    [session, login, register, logout, updateUser],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
