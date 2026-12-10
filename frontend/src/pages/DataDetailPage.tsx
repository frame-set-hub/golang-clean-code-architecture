import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ApiError, apiClient } from '../api/client'
import { StatusBanner } from '../components/StatusBanner'
import type { AvroField, CrudRecord } from '../types/api'
import { formatFieldValue } from '../utils/format'

export function DataDetailPage() {
  const { slug = 'users', id = '' } = useParams<{ slug: string; id: string }>()

  const [record, setRecord] = useState<CrudRecord | null>(null)
  const [fields, setFields] = useState<AvroField[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<{ message: string; traceId?: string } | null>(null)

  const loadDetail = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await apiClient.getDetail(slug, id)
      setRecord(res.data)
      if (res.data_schema?.fields) {
        setFields(res.data_schema.fields)
      } else {
        setFields(
          Object.keys(res.data).map((name) => ({ name, type: 'string' })),
        )
      }
    } catch (err) {
      if (err instanceof ApiError) {
        setError({ message: err.message, traceId: err.traceId })
      } else if (err instanceof Error) {
        setError({ message: err.message })
      } else {
        setError({ message: 'Failed to load record detail' })
      }
    } finally {
      setLoading(false)
    }
  }, [slug, id])

  useEffect(() => {
    void loadDetail()
  }, [loadDetail])

  return (
    <section className="card">
      <div className="section-header">
        <div>
          <Link to={`/data/${slug}`} className="back-link">
            &larr; Back to {slug}
          </Link>
          <h1 className="page-title">
            {slug} #{id}
          </h1>
        </div>
        <button
          type="button"
          className="btn btn-secondary"
          onClick={() => void loadDetail()}
          disabled={loading}
        >
          Refresh
        </button>
      </div>

      {loading ? <StatusBanner variant="loading" message="Loading detail..." /> : null}

      {error ? (
        <StatusBanner
          variant="error"
          message={error.message}
          detail={error.traceId ? `Trace ID: ${error.traceId}` : undefined}
        />
      ) : null}

      {!loading && !error && !record ? (
        <StatusBanner variant="empty" message="Record not found." />
      ) : null}

      {!loading && !error && record ? (
        <dl className="detail-grid">
          {fields.map((field) => (
            <div className="detail-item" key={field.name}>
              <dt>
                {field.name}{' '}
                <span className="field-type-hint">({field.type})</span>
              </dt>
              <dd>{formatFieldValue(record[field.name], field.type)}</dd>
            </div>
          ))}
        </dl>
      ) : null}
    </section>
  )
}
