import type { UserEntity } from '../types/api'

export interface SessionState {
  user: UserEntity | null
  access: string | null
  refresh: string | null
}

const STORAGE_KEY = 'clean_arch_auth_session'
const EMPTY_SESSION: SessionState = { user: null, access: null, refresh: null }

type SessionListener = (session: SessionState) => void

let memorySession: SessionState | null = null
const listeners = new Set<SessionListener>()

function readFromStorage(): SessionState {
  if (typeof window === 'undefined') {
    return { ...EMPTY_SESSION }
  }
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY)
    if (!raw) {
      return { ...EMPTY_SESSION }
    }
    const parsed = JSON.parse(raw) as Partial<SessionState>
    return {
      user: parsed.user ?? null,
      access: typeof parsed.access === 'string' ? parsed.access : null,
      refresh: typeof parsed.refresh === 'string' ? parsed.refresh : null,
    }
  } catch {
    return { ...EMPTY_SESSION }
  }
}

function writeToStorage(session: SessionState): void {
  if (typeof window === 'undefined') {
    return
  }
  try {
    if (!session.access && !session.refresh && !session.user) {
      window.localStorage.removeItem(STORAGE_KEY)
    } else {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(session))
    }
  } catch {
    // Ignore storage quota or private mode failures; memory session still works.
  }
}

function emit(session: SessionState): void {
  for (const listener of listeners) {
    listener(session)
  }
}

export function getSession(): SessionState {
  if (memorySession === null) {
    memorySession = readFromStorage()
  }
  return memorySession
}

export function setSession(next: SessionState): void {
  memorySession = {
    user: next.user,
    access: next.access,
    refresh: next.refresh,
  }
  writeToStorage(memorySession)
  emit(memorySession)
}

export function clearSession(): void {
  memorySession = { ...EMPTY_SESSION }
  writeToStorage(memorySession)
  emit(memorySession)
}

export function resetSessionCacheForTests(): void {
  memorySession = null
}

export function subscribeSession(listener: SessionListener): () => void {
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
  }
}
