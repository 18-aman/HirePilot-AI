import { ArrowDownRight } from 'lucide-react'
import { Link } from 'react-router'
import type { SessionRow } from '../types/contracts'
import { formatDate } from '../features/sessions'
import { StatusBadge } from './ui'

export function SessionTable({ rows }: { rows: SessionRow[] }) {
  return <div className="table-wrap" role="region" aria-label="Interview table" tabIndex={0}>
    <table><caption className="sr-only">Candidate interview sessions and report links</caption><thead><tr><th scope="col">Candidate</th><th scope="col">Role</th><th scope="col">Status</th>
      <th scope="col">Created</th><th scope="col">Technical score</th><th scope="col"><span className="sr-only">Report</span></th>
    </tr></thead>
    <tbody>{rows.map((row) => {
      const identity = row.name || row.email || 'Candidate unavailable'
      return <tr key={row.reference}>
        <td><div className="person"><span className="avatar" aria-hidden="true">{identity.trim().slice(0, 1).toUpperCase()}</span>
          <div><strong>{identity}</strong>{row.name && row.email && <small>{row.email}</small>}</div>
        </div></td>
        <td>{row.role_name || 'Unavailable'}</td>
        <td><StatusBadge status={row.status} /></td>
        <td className="timestamp"><time dateTime={row.created_at}>{formatDate(row.created_at)}</time></td>
        <td className="table-score">{row.final_score && row.final_score !== 'N/A' ? row.final_score : <span className="muted">Unavailable</span>}</td>
        <td><Link className="table-link" aria-label={`View report for ${identity}`} to={`/interviews/${row.reference}`}>Report <ArrowDownRight size={13} aria-hidden="true" /></Link></td>
      </tr>
    })}</tbody></table>
  </div>
}
