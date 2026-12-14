import { AlertCircle, Inbox, LoaderCircle } from 'lucide-react'
import type { ReactNode } from 'react'
import { statusLabel } from '../features/sessions'

const tone: Record<string, string> = {
  PENDING: 'pending', IN_PROGRESS: 'active', COMPLETED: 'complete', INCOMPLETE: 'incomplete',
}

export const StatusBadge = ({ status }: { status: string }) => (
  <span className={`badge ${tone[status] ?? 'neutral'}`}><i aria-hidden="true" />{statusLabel(status)}</span>
)

export const Loading = ({ children }: { children: ReactNode }) => (
  <div className="panel state" role="status"><LoaderCircle aria-hidden="true" size={23} />{children}</div>
)

export const Empty = ({ title, children }: { title: string; children?: ReactNode }) => (
  <div className="state"><span className="state-icon"><Inbox size={22} aria-hidden="true" /></span>
    <strong>{title}</strong>{children && <div className="muted">{children}</div>}
  </div>
)

export const Failure = ({ title, children, retry }: { title: string; children?: ReactNode; retry?: () => void }) => (
  <div className="alert danger" role="alert"><AlertCircle size={18} aria-hidden="true" />
    <div><strong>{title}</strong>{children && <div>{children}</div>}
      {retry && <button type="button" className="button secondary compact mt-3" onClick={retry}>Try again</button>}
    </div>
  </div>
)

export function PageTitle({ eyebrow, title, description, action }: {
  eyebrow?: string; title: string; description?: string; action?: ReactNode
}) {
  return <div className="page-intro">
    <div>{eyebrow && <div className="eyebrow">{eyebrow}</div>}<h1>{title}</h1>{description && <p>{description}</p>}</div>
    {action}
  </div>
}
