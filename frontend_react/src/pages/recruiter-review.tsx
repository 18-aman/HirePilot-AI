import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'
import { Failure } from '../components/ui'
import { useAuth } from '../features/auth'
import type { Application, Candidate } from '../features/candidates'
import { displayLabel } from '../features/jobs'
import { colors } from '../features/review'
import type { Note, Tag } from '../features/review'
import { formatDate } from '../features/sessions'
import { ConfirmDialog } from '../components/confirm-dialog'

export const tagsKey = ['recruiter-tags'] as const
export const reviewKey = (id: string) => ['recruiter-review', id] as const

export function CandidateReview({ candidate, applications }: { candidate: Candidate; applications: Application[] }) {
  return <>
    <NotesPanel id={candidate.id} archived={candidate.archived} applications={applications} />
    <TagsPanel id={candidate.id} archived={candidate.archived} />
    <ActivityPanel id={candidate.id} applications={applications} />
  </>
}

function NotesPanel({ id, archived, applications }: { id: string; archived: boolean; applications: Application[] }) {
  const { api } = useAuth()
  const cache = useQueryClient()
  const [body, setBody] = useState('')
  const [applicationId, setApplicationId] = useState('')
  const [notice, setNotice] = useState('')
  const query = useQuery({ queryKey: [...reviewKey(id), 'notes'], queryFn: ({ signal }) => api!.notes(id, signal) })
  const add = useMutation({ mutationFn: () => api!.addNote(id, body, applicationId || null), onSuccess: () => {
    setBody(''); setNotice('Note added.'); void cache.invalidateQueries({ queryKey: reviewKey(id) })
  } })
  return <section className="panel form-panel job-section"><h2>Recruiter notes</h2>
    <p className="muted">Private to this recruiter workspace.</p>
    {!archived && <form onSubmit={event => { event.preventDefault(); setNotice(''); add.mutate() }}>
      <div className="field"><label htmlFor="note-scope">Note scope</label><select id="note-scope" value={applicationId} onChange={event => setApplicationId(event.target.value)}>
        <option value="">Candidate profile</option>{applications.map(item => <option key={item.id} value={item.id}>{item.title}</option>)}</select></div>
      <div className="field"><label htmlFor="note-body">Note text</label><textarea id="note-body" value={body} rows={3} maxLength={4000} required onChange={event => setBody(event.target.value)} /></div>
      <button className="button secondary" disabled={!body.trim() || add.isPending}>Add note</button>
    </form>}
    {notice && <p role="status">{notice}</p>}
    {add.isError && <Failure title="Could not add note">{add.error.message}</Failure>}
    {query.isPending ? <p role="status">Loading notes…</p> : query.isError ? <Failure title="Could not load notes" retry={() => void query.refetch()}>{query.error.message}</Failure>
      : query.data.length ? query.data.map(note => <NoteRow key={note.id} id={id} note={note} readOnly={archived}
        scope={note.application_id ? applications.find(item => item.id === note.application_id)?.title ?? 'Job application' : 'Candidate profile'} />) : <p>No recruiter notes yet.</p>}
  </section>
}

function NoteRow({ id, note, scope, readOnly }: { id: string; note: Note; scope: string; readOnly: boolean }) {
  const { api } = useAuth()
  const cache = useQueryClient()
  const [edit, setEdit] = useState(false)
  const [confirmArchive, setConfirmArchive] = useState(false)
  const [body, setBody] = useState(note.body)
  const save = useMutation({ mutationFn: (archive: boolean) => archive ? api!.archiveNote(id, note.id, note.version)
    : api!.editNote(id, note.id, body, note.version), onSuccess: () => { setEdit(false); void cache.invalidateQueries({ queryKey: reviewKey(id) }) } })
  return <article className="job-section"><h3>{scope}{note.archived ? ' · Archived' : ''}</h3>
    <p className="muted">You · {formatDate(note.created_at)}{note.updated_at !== note.created_at ? ` · Edited ${formatDate(note.updated_at)}` : ''}</p>
    {edit ? <form onSubmit={event => { event.preventDefault(); save.mutate(false) }}>
      <div className="field"><label htmlFor={`note-${note.id}`}>Edit note text</label><textarea id={`note-${note.id}`} rows={3} value={body} maxLength={4000} onChange={event => setBody(event.target.value)} /></div>
      <button className="button secondary" disabled={!body.trim() || save.isPending}>Save note</button>{' '}
      <button type="button" className="button secondary" onClick={() => setEdit(false)}>Cancel</button>
    </form> : <p className="job-description">{note.body}</p>}
    {!note.archived && !readOnly && !edit && <div className="job-actions">
      <button className="button secondary" onClick={() => { setBody(note.body); setEdit(true) }}>Edit note</button>
      <button className="button secondary" disabled={save.isPending} onClick={() => setConfirmArchive(true)}>Archive note</button>
    </div>}
    {confirmArchive && <ConfirmDialog title="Archive this note?" description="The note will remain in the history."
      confirmLabel="Confirm archive" onCancel={() => setConfirmArchive(false)} onConfirm={() => { setConfirmArchive(false); save.mutate(true) }} />}
    {save.isError && <Failure title="Could not update note" retry={() => void cache.invalidateQueries({ queryKey: reviewKey(id) })}>{save.error.message}</Failure>}
  </article>
}

function TagsPanel({ id, archived }: { id: string; archived: boolean }) {
  const { api } = useAuth()
  const cache = useQueryClient()
  const [name, setName] = useState('')
  const [color, setColor] = useState<Tag['color']>(null)
  const [selected, select] = useState<Tag | null>(null)
  const [confirmArchive, setConfirmArchive] = useState(false)
  const [notice, setNotice] = useState('')
  const tags = useQuery({ queryKey: tagsKey, queryFn: ({ signal }) => api!.tags(signal) })
  const assigned = useQuery({ queryKey: [...reviewKey(id), 'tags'], queryFn: ({ signal }) => api!.assignedTags(id, signal) })
  const refresh = () => { void cache.invalidateQueries({ queryKey: tagsKey }); void cache.invalidateQueries({ queryKey: reviewKey(id) });
    void cache.invalidateQueries({ queryKey: ['candidates'] }) }
  const save = useMutation({ mutationFn: (archive: boolean) => selected ? (archive ? api!.archiveTag(selected.id, selected.version)
    : api!.editTag(selected.id, name, color, selected.version)) : api!.addTag(name, color), onSuccess: result => {
    refresh(); select(null); setName(''); setColor(null); setNotice(result.archived ? 'Tag archived.' : 'Tag saved.')
  } })
  const assign = useMutation({ mutationFn: ({ id: tag, assigned }: { id: string; assigned: boolean }) => api!.assignTag(id, tag, assigned),
    onSuccess: result => { refresh(); setNotice(result.assigned ? 'Tag assigned.' : 'Tag removed.') } })
  return <section className="panel form-panel job-section"><h2>Candidate tags</h2>
    {(tags.isPending || assigned.isPending) && <p role="status">Loading tags…</p>}
    {(tags.isError || assigned.isError) && <Failure title="Could not load tags" retry={refresh}>{tags.error?.message || assigned.error?.message}</Failure>}
    {tags.data?.length === 0 && <p>No tags yet.</p>}
    {tags.data && assigned.data && <ul className="job-list">{tags.data.map(tag => {
      const hasTag = assigned.data.includes(tag.id)
      if (archived && !hasTag) return null
      return <li key={tag.id}><span className="job-status" data-tag-color={tag.color ?? 'slate'}>{tag.name}</span>
        <div className="job-actions"><button className="button secondary" disabled={assign.isPending} onClick={() => assign.mutate({ id: tag.id, assigned: !hasTag })}>
          {hasTag ? 'Remove' : 'Assign'} {tag.name}</button>
          {!archived && <button className="button secondary" onClick={() => { select(tag); setName(tag.name); setColor(tag.color) }}>Edit {tag.name}</button>}</div>
      </li>
    })}</ul>}
    {!archived && <form onSubmit={event => { event.preventDefault(); save.mutate(false) }}>
      <div className="job-fields"><div className="field"><label htmlFor="tag-name">Tag name</label><input id="tag-name" maxLength={80} required value={name} onChange={event => setName(event.target.value)} /></div>
        <div className="field"><label htmlFor="tag-color">Tag color</label><select id="tag-color" value={color ?? ''} onChange={event => setColor((event.target.value || null) as Tag['color'])}>
          <option value="">Default</option>{colors.map(value => <option key={value} value={value}>{displayLabel(value)}</option>)}</select></div></div>
      <div className="job-actions"><button className="button secondary" disabled={!name.trim() || save.isPending}>{selected ? 'Save tag' : 'Create tag'}</button>
        {selected && <><button type="button" className="button secondary" onClick={() => { select(null); setName(''); setColor(null) }}>Cancel edit</button>
          <button type="button" className="button secondary" disabled={save.isPending} onClick={() => setConfirmArchive(true)}>Archive tag</button></>}</div>
    </form>}
    {confirmArchive && <ConfirmDialog title="Archive this unused tag?" description="The tag remains in historical activity."
      confirmLabel="Confirm archive" onCancel={() => setConfirmArchive(false)} onConfirm={() => { setConfirmArchive(false); save.mutate(true) }} />}
    {notice && <p role="status">{notice}</p>}
    {(assign.isError || save.isError) && <Failure title="Could not update tags" retry={refresh}>{assign.error?.message || save.error?.message}</Failure>}
  </section>
}

function ActivityPanel({ id, applications }: { id: string; applications: Application[] }) {
  const { api } = useAuth()
  const [offset, setOffset] = useState(0)
  const query = useQuery({ queryKey: [...reviewKey(id), 'activity', offset], queryFn: ({ signal }) => api!.activity(id, offset, signal) })
  return <section className="panel form-panel job-section"><h2>Application activity</h2>
    {query.isPending ? <p role="status">Loading activity…</p> : query.isError ? <Failure title="Could not load activity" retry={() => void query.refetch()}>{query.error.message}</Failure>
      : <>{query.data.items.length ? <ol className="job-list">{query.data.items.map((item, index) => <li key={`${item.occurred_at}-${index}`}>
        <div><strong>{displayLabel(item.event)}</strong>{item.application_id && <p>{applications.find(app => app.id === item.application_id)?.title ?? 'Job application'}</p>}
          {item.detail && <p className="job-description">{item.detail}</p>}</div><span className="muted">{formatDate(item.occurred_at)}</span>
      </li>)}</ol> : <p>No activity yet.</p>}
        {(offset > 0 || query.data.more) && <Pagination offset={offset} more={query.data.more} setOffset={setOffset} />}</>}
  </section>
}

function Pagination({ offset, more, setOffset }: { offset: number; more: boolean; setOffset: (offset: number) => void }) {
  return <div className="job-actions"><button className="button secondary" disabled={!offset} onClick={() => setOffset(offset - 20)}>Previous</button>
    <button className="button secondary" disabled={!more} onClick={() => setOffset(offset + 20)}>Next</button></div>
}

export function JobReview({ id }: { id: string }) {
  const { api } = useAuth()
  const [shortlist, setShortlist] = useState(false)
  const [offset, setOffset] = useState(0)
  const query = useQuery({ queryKey: ['job-review', id, shortlist, offset], queryFn: ({ signal }) => api!.jobReview(id, shortlist, offset, signal) })
  return <section className="panel form-panel job-section"><h2>Application review</h2>
    <label><input type="checkbox" checked={shortlist} onChange={event => { setShortlist(event.target.checked); setOffset(0) }} /> Shortlisted only</label>
    <p className="muted">Recruiters record decisions on individual applications.</p>
    {query.isPending ? <p role="status">Loading applications…</p> : query.isError ? <Failure title="Could not load applications" retry={() => void query.refetch()}>{query.error.message}</Failure>
      : <>{query.data.items.length ? <ul className="job-list">{query.data.items.map(item => <li key={item.application_id}>
        <div><Link to={`/candidates/${item.candidate_id}#application-${item.application_id}`}>{item.full_name || item.email}</Link>
          <p className="muted">{item.decision ? displayLabel(item.decision) : 'Pending recruiter review'}</p></div>
        {item.report_reference && <Link to={`/interviews/${item.report_reference}`}>View report</Link>}
      </li>)}</ul> : <p>{shortlist ? 'No shortlisted applications.' : 'No applications yet.'}</p>}
        {(offset > 0 || query.data.more) && <Pagination offset={offset} more={query.data.more} setOffset={setOffset} />}</>}
  </section>
}
