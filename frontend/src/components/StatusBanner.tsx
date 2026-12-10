import type { ReactNode } from 'react'

interface StatusBannerProps {
  variant: 'loading' | 'empty' | 'error'
  message: string
  detail?: string
  action?: ReactNode
}

export function StatusBanner({
  variant,
  message,
  detail,
  action,
}: StatusBannerProps) {
  return (
    <div
      className={`status-banner status-${variant}`}
      role={variant === 'error' ? 'alert' : 'status'}
    >
      <div className="status-content">
        <p className="status-message">{message}</p>
        {detail ? <p className="status-detail">{detail}</p> : null}
      </div>
      {action ? <div className="status-action">{action}</div> : null}
    </div>
  )
}
