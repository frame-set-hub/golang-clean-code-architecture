import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type KeyboardEvent,
} from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { ApiError, apiClient } from '../api/client'
import { StatusBanner } from '../components/StatusBanner'
import {
  EXPOSED_SLUGS,
  type AvroSchema,
  type CrudRecord,
  type ExposedSlug,
} from '../types/api'
import { formatFieldValue } from '../utils/format'

const PAGE_SIZES = [10, 20, 50] as const

function resolveSlug(rawSlug: string | undefined): ExposedSlug {
  if (rawSlug && (EXPOSED_SLUGS as readonly string[]).includes(rawSlug)) {
    return rawSlug as ExposedSlug
  }
  return 'users'
}

export function DataBrowserPage() {
  const { slug: routeSlug } = useParams<{ slug?: string }>()
  const navigate = useNavigate()
  const activeSlug = resolveSlug(routeSlug)

  const [prevSlug, setPrevSlug] = useState(activeSlug)
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState<number>(10)
  const [draftFilters, setDraftFilters] = useState<Record<string, string>>({})
  const [appliedFilters, setAppliedFilters] = useState<Record<string, string>>({})

  const [records, setRecords] = useState<CrudRecord[]>([])
  const [schema, setSchema] = useState<AvroSchema | null>(null)
  const [totalData, setTotalData] = useState(0)
  const [totalPage, setTotalPage] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<{ message: string; traceId?: string } | null>(null)

  const requestIdRef = useRef(0)

  if (prevSlug !== activeSlug) {
    setPrevSlug(activeSlug)
    setPage(1)
    setDraftFilters({})
    setAppliedFilters({})
    setSchema(null)
    setRecords([])
    setTotalData(0)
    setTotalPage(0)
    setError(null)
    setLoading(true)
  }

  const fetchList = useCallback(async () => {
    const requestId = ++requestIdRef.current
    setLoading(true)
    setError(null)
    try {
      const res = await apiClient.listData(activeSlug, {
        page,
        pageSize,
        filters: appliedFilters,
      })
      if (requestId !== requestIdRef.current) {
        return
      }
      setRecords(res.data)
      setSchema(res.data_schema)
      setTotalData(res.total_data)
      setTotalPage(res.total_page)
    } catch (err) {
      if (requestId !== requestIdRef.current) {
        return
      }
      if (err instanceof ApiError) {
        setError({ message: err.message, traceId: err.traceId })
      } else if (err instanceof Error) {
        setError({ message: err.message })
      } else {
        setError({ message: 'Failed to fetch records' })
      }
    } finally {
      if (requestId === requestIdRef.current) {
        setLoading(false)
      }
    }
  }, [activeSlug, page, pageSize, appliedFilters])

  useEffect(() => {
    void fetchList()
    return () => {
      requestIdRef.current += 1
    }
  }, [fetchList])

  const handleSlugChange = (nextSlug: string) => {
    navigate(`/data/${nextSlug}`)
  }

  const handlePageSizeChange = (nextSize: number) => {
    setPage(1)
    setPageSize(nextSize)
  }

  const handleApplyFilters = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setPage(1)
    setAppliedFilters({ ...draftFilters })
  }

  const handleClearFilters = () => {
    setPage(1)
    setDraftFilters({})
    setAppliedFilters({})
  }

  const handleRowOpen = (row: CrudRecord) => {
    const idValue = row.id
    if (idValue !== undefined && idValue !== null) {
      navigate(`/data/${activeSlug}/${encodeURIComponent(String(idValue))}`)
    }
  }

  const handleRowKeyDown = (event: KeyboardEvent<HTMLTableRowElement>, row: CrudRecord) => {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault()
      handleRowOpen(row)
    }
  }

  const fields = schema?.fields ?? []
  const displayTotalPages = Math.max(totalPage, 1)

  return (
    <div className="stack-lg">
      <section className="card">
        <div className="section-header">
          <div>
            <h1 className="page-title">Generic Data Browser</h1>
            <p className="page-subtitle">
              Columns and filters are generated from <code>data_schema.fields</code>.
            </p>
          </div>

          <div className="toolbar-controls">
            <label className="inline-control">
              <span>Model</span>
              <select
                aria-label="Model"
                value={activeSlug}
                onChange={(e) => handleSlugChange(e.target.value)}
              >
                {EXPOSED_SLUGS.map((slugOption) => (
                  <option key={slugOption} value={slugOption}>
                    {slugOption}
                  </option>
                ))}
              </select>
            </label>

            <label className="inline-control">
              <span>Page Size</span>
              <select
                aria-label="Page size"
                value={pageSize}
                onChange={(e) => handlePageSizeChange(Number(e.target.value))}
              >
                {PAGE_SIZES.map((size) => (
                  <option key={size} value={size}>
                    {size}
                  </option>
                ))}
              </select>
            </label>
          </div>
        </div>

        {fields.length > 0 ? (
          <form className="filter-form" onSubmit={handleApplyFilters}>
            <div className="filter-grid">
              {fields.map((field) => (
                <div className="field-group" key={field.name}>
                  <label htmlFor={`filter-${field.name}`}>
                    {field.name}{' '}
                    <span className="field-type-hint">({field.type})</span>
                  </label>
                  <input
                    id={`filter-${field.name}`}
                    type="text"
                    value={draftFilters[field.name] ?? ''}
                    onChange={(e) =>
                      setDraftFilters((prev) => ({
                        ...prev,
                        [field.name]: e.target.value,
                      }))
                    }
                    placeholder={`Filter ${field.name}...`}
                  />
                </div>
              ))}
            </div>
            <div className="filter-actions">
              <button type="submit" className="btn btn-primary">
                Apply Filters
              </button>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={handleClearFilters}
              >
                Clear
              </button>
            </div>
          </form>
        ) : null}
      </section>

      <section className="card">
        {loading ? (
          <StatusBanner variant="loading" message={`Loading ${activeSlug}...`} />
        ) : null}

        {error ? (
          <StatusBanner
            variant="error"
            message={error.message}
            detail={error.traceId ? `Trace ID: ${error.traceId}` : undefined}
            action={
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => void fetchList()}
              >
                Retry
              </button>
            }
          />
        ) : null}

        {!loading && !error && records.length === 0 ? (
          <StatusBanner
            variant="empty"
            message={`No ${activeSlug} records matched the current query.`}
          />
        ) : null}

        {!loading && !error && records.length > 0 && fields.length > 0 ? (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  {fields.map((field) => (
                    <th key={field.name} scope="col">
                      <span>{field.name}</span>
                      <span className="col-type">{field.type}</span>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {records.map((row, rowIndex) => (
                  <tr
                    key={String(row.id ?? rowIndex)}
                    className="clickable-row"
                    tabIndex={0}
                    onClick={() => handleRowOpen(row)}
                    onKeyDown={(e) => handleRowKeyDown(e, row)}
                  >
                    {fields.map((field) => (
                      <td key={field.name}>
                        {formatFieldValue(row[field.name], field.type)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}

        <div className="pagination-bar">
          <span className="pagination-meta">
            Total: <strong>{totalData}</strong> records · Page{' '}
            <strong>{page}</strong> of <strong>{displayTotalPages}</strong>
          </span>

          <div className="pagination-buttons">
            <button
              type="button"
              className="btn btn-secondary"
              disabled={loading || page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
            >
              Previous
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              disabled={loading || totalPage === 0 || page >= totalPage}
              onClick={() => setPage((p) => p + 1)}
            >
              Next
            </button>
          </div>
        </div>
      </section>
    </div>
  )
}
