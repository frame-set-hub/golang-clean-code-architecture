export interface MonitorInfo {
  name: string
  version: string
}

export interface UserEntity {
  id: number
  email: string
  first_name: string
  last_name: string
  created_at: string
  updated_at: string
}

export interface TokenPair {
  access: string
  refresh: string
}

export interface LoginResponse {
  user: UserEntity
  token: TokenPair
}

export interface RegisterPayload {
  email: string
  password: string
  first_name: string
  last_name: string
}

export interface LoginPayload {
  email: string
  password: string
}

export interface AvroField {
  name: string
  type: string
}

export interface AvroSchema {
  type: string
  name: string
  fields: AvroField[]
}

export type CrudRecord = Record<string, unknown>

export interface DataResponse {
  code: number
  data: CrudRecord
  message: string
  data_schema: AvroSchema | null
}

export interface DataListResponse {
  code: number
  data: CrudRecord[]
  page: number
  page_size: number
  total_page: number
  total_data: number
  message: string
  data_schema: AvroSchema | null
}

export interface ApiErrorPayload {
  trace_id?: string
  message?: string
}

export type ExposedSlug = 'users' | 'user-permissions'

export const EXPOSED_SLUGS: readonly ExposedSlug[] = [
  'users',
  'user-permissions',
] as const
