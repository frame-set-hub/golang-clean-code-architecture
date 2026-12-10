import '@testing-library/jest-dom'
import { afterEach } from 'vitest'
import { cleanup } from '@testing-library/react'
import { resetSessionCacheForTests } from '../auth/session'

afterEach(() => {
  cleanup()
  localStorage.clear()
  resetSessionCacheForTests()
})
