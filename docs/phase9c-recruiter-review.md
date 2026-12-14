# Phase 9C · Recruiter review

Candidate Details now includes private notes, tags, and a paginated activity timeline. Recruiters can record a reason when changing an application decision. Job Details lists applications, offers a shortlist filter, and links directly to existing reports when one is available.

## Architecture and security

Migration `0006_recruiter_review` adds notes, workspace tags, candidate assignments, and recruiter review events. It also adds nullable decision reasons and actor references to the existing status ledger. Existing entries keep their original timestamps. The migration does not infer an author or reason for earlier decisions. Composite foreign keys bind notes and review events to the candidate, application, and recruiter. APIs obtain ownership and author identity from the existing JWT-backed recruiter session. Public interview responses have no notes, tags, or decisions.

Notes have an immutable candidate or application scope, an author, timestamps, and an optimistic version. Archiving preserves the text and metadata. The timeline records note creation, edits, and archives without copying note text. The current and archived note bodies remain readable by the owner. Previous versions of edited note text are outside this phase. React renders notes and decision reasons as plain text.

Tag names are trimmed and matched case-insensitively within one recruiter workspace. Tags can use a color from the fixed palette. Assignment and removal are idempotent and record activity only when the membership changes. A tag in use cannot be archived. Archived names remain reserved. Archiving and assignment lock the same tag row to prevent an assignment to an archived tag. Tags are entered by recruiters, and the application generates no sensitive classifications.

Recruitment actions still use the existing application decision API. Review can lead to shortlisting or rejection, and a rejected application can move back under review with a reason. Withdrawal remains terminal. Reasons are optional for other transitions, and the React UI asks for confirmation before shortlisting, rejecting, withdrawing, or reconsidering a rejection. Evaluator output and interview progress remain separate from the recruiter decision ledger.

The activity timeline uses the candidate and application creation timestamps, existing invitation and interview status events, and the new note and tag events. It displays newest first and paginates in blocks of 20 in the React workspace. Legacy events appear only when a source record exists. The job review list uses the same persisted decisions and the existing hashed report URLs.

## API contracts

All routes below require recruiter authentication. Writes return `404` for foreign records, `409` for stale versions or invalid lifecycle transitions, and `422` for invalid bodies. The existing status endpoint also accepts a `reason` of up to 1,000 characters.

| Endpoint | Contract |
|---|---|
| `GET /recruiter/candidates/{id}/notes` | Returns private notes in creation order, newest first, including archived notes. |
| `POST /recruiter/candidates/{id}/notes` | Accepts `{body, application_id?}`. Omit the application to create a profile note. |
| `PUT /recruiter/candidates/{id}/notes/{note_id}` | Accepts `{body, version}`. |
| `POST /recruiter/candidates/{id}/notes/{note_id}/archive` | Accepts `{version}` and preserves the note. |
| `GET /recruiter/tags` | Lists active workspace tags. `include_archived=true` adds archived tags. |
| `POST /recruiter/tags` | Accepts `{name, color?}`. |
| `PUT /recruiter/tags/{id}` | Accepts `{name, color?, version}`. |
| `POST /recruiter/tags/{id}/archive` | Accepts `{version}`. The tag must be unused. |
| `GET /recruiter/candidates/{id}/tags` | Returns assigned tag IDs. |
| `PUT /recruiter/candidates/{id}/tags/{tag_id}` | Accepts `{assigned}`. |
| `GET /recruiter/candidates?tag_id=…` | Filters the existing owner-scoped candidate list by tag. |
| `GET /recruiter/candidates/{id}/activity` | Accepts `limit` and `offset`. Returns `{items, more}`. |
| `GET /recruiter/jobs/{id}/review` | Accepts `shortlisted`, `limit`, and `offset`. Returns linked applicants, decisions, and the most recent report reference when available. |

## Local migration and limits

Use the PostgreSQL 15 backup procedure and isolated endpoints in [local Docker development](local-docker-development.md). From the repository root, run the normal versioned migration command `.\.venv\Scripts\python.exe dev\hirepilot.py migrate`. The offline development launcher remains `.\.venv\Scripts\python.exe dev\hirepilot.py serve`.

Phase 9C has no hard deletion of historical records, automatic ranking, inferred activity, or automated recruiter decisions. Notes and tags are scoped to the existing single-recruiter workspace model, and archives are retained under the existing local retention policy.

## Verification results

Migration `0006` ran on the isolated test database before it was applied to `hirepilot_dev` at `127.0.0.1:5433`. The private PostgreSQL 15 backup passed its archive catalog, full decode, and SHA-256 copy checks. The migration added four empty review tables with 20 validated constraints and nine valid indexes. Fingerprints matched across all 13 pre-existing tables, and repeating the migration left the ledger and data unchanged.

The complete backend suite passed 261 tests, including real isolated PostgreSQL and Redis integration. Vitest passed 13 tests, mocked Playwright passed 22 tests, and full-stack Playwright passed four tests. The new browser scenario exercised safe plain-text note rendering, tag assignment, explicit shortlisting, activity persistence after reload, and public invitation payload isolation. Strict TypeScript and the production build passed. Vite reported the existing 500 kB entry-chunk warning threshold on a roughly 533 kB minified entry bundle.
