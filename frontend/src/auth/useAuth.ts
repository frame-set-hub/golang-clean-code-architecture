import { createContext, useContext } from 'react'
import type { LoginPayload, LoginResponse, RegisterPayload, UserEntity } from '../types/api'

export interface AuthContextValue {
  user: UserEntity | null
  accessToken: string | null
  refreshToken: string | null
  isAuthenticated: boolean
  login: (payload: LoginPayload) => Promise<LoginResponse>
  register: (payload: RegisterPayload) => Promise<UserEntity>
  logout: () => Promise<void>
  updateUser: (user: UserEntity) => void
}

export const AuthContext = createContext<AuthContextValue | null>(null)

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return ctx
}
