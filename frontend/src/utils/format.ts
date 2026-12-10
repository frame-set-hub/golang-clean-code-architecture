export function formatDateTime(value: unknown): string {
  if (value === null || value === undefined || value === '') {
    return '—'
  }
  const text = String(value)
  const parsed = new Date(text)
  if (Number.isNaN(parsed.getTime())) {
    return text
  }
  return parsed.toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  })
}

export function formatFieldValue(value: unknown, fieldType: string): string {
  if (value === null || value === undefined || value === '') {
    return '—'
  }
  if (fieldType === 'datetime') {
    return formatDateTime(value)
  }
  if (typeof value === 'object') {
    return JSON.stringify(value)
  }
  return String(value)
}
