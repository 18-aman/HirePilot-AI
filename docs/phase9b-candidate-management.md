# Phase 9B · Candidate Profiles and Application Tracking

The Candidates workspace gives each recruiter one profile per normalized email. A profile can have applications for several jobs. Each application can have several separately authorized interview sessions. Candidate sessions still own their invitation, issued role and description, interview state, and report. Job interview settings remain pinned to the existing immutable snapshot.

## Storage and ownership

Migration `0005_candidate_applications` adds `candidate_profiles`, `job_applications`, `application_interviews`, and `application_status_history`. Owner-aware foreign keys require the candidate, job, application, and linked interview to belong to the same recruiter. A single candidate–job pair identifies an application. Two recruiters can independently store the same email. The API trims email whitespace and case-folds the full address. An explicit duplicate create returns `409` and preserves the existing profile. Job-linked email invitations reuse matching profiles or create an email-only profile whose other fields are blank until a recruiter enters them.

The existing invitation transaction commits the profile or application as needed, the candidate session, the immutable job snapshot, the application link, and the outbox and replay entries together. Exact idempotency-key replay can retrieve a batch already committed even if a job has been closed. A new repeat interview requires a selected candidate, a finished earlier interview, and a fresh idempotency key. Existing open interviews block another invitation. Unused invitations expire under the existing 24-hour window. Ad hoc invitations and historical reports continue to work through the legacy recruiter interview workspace. Migration `0005` does not infer candidate identities or backfill older invitations.

## Progress and recruitment decisions

Interview activity starts at New application, then moves through Invited, Interview in progress, Interview completed or Interview incomplete. PostgreSQL records actual start and finish changes in the application status timeline in the same transaction as the session update. A repeat adds another session and timeline entries to the same application. The application summary gives priority to an interview in progress or a fresh invitation when a repeat is underway.

Recruiters separately control Under review, Shortlisted, Rejected, and Withdrawn. Shortlisting requires a prior review stage. Rejected and withdrawn applications are terminal in Phase 9B. Every decision change records its timestamp. Assessment scores do not set recruitment decisions. Profile edits, archive requests, and decision changes carry the current version to prevent lost updates.

## API and React routes

All candidate routes require the existing authenticated recruiter session. Ownership checks return `404` for foreign records. Validation errors return `422`, stale edits and unavailable transitions return `409`.

| Method and path | Behavior |
|---|---|
| `GET /recruiter/candidates` | Searches name, email or role with `q`, filters `active`, `archived`, or `all` with `status`, accepts an owner-scoped `job_id` filter, and paginates via `limit` and `offset`. The list omits phone, education, and experience. |
| `POST /recruiter/candidates` | Creates a named profile with normalized email. |
| `GET /recruiter/candidates/{id}` | Loads profile details without raw résumés or application transcripts. |
| `PUT /recruiter/candidates/{id}` | Updates the profile using its current `version`. |
| `POST /recruiter/candidates/{id}/archive` | Archives a profile using its current `version`. |
| `GET /recruiter/candidates/{id}/applications` | Lists applications, timestamped transitions, and minimal interview summaries with SHA-256 report references. |
| `POST /recruiter/candidates/{id}/applications` | Links an active job using `{job_id,source}`. Repeating the link retains the original application and source. |
| `POST /recruiter/candidates/{id}/applications/{application_id}/status` | Records a recruiter decision using `{status,version}`. |
| `POST /recruiter/jobs/{job_id}/invitations` | Accepts `{candidate_emails}` or `{candidate_id,repeat}` and the existing `Idempotency-Key` header. |

The sidebar links to `/app/candidates`. `/app/candidates/new` and `/app/candidates/:id/edit` use a shared form. `/app/candidates/:id` shows the profile, application sources, progress, status history, and interview links to the existing assessment report. `/app/jobs/:id/invite` accepts a searchable candidate selection or email addresses. The candidate profile also links directly to a selected-candidate invitation.

## Privacy and retention

Profile fields are entered by a recruiter. No demographic traits, résumé-derived skills, or hiring recommendations are generated. The application listing uses a non-bearer hashed reference for report navigation. Reports remain subject to the existing recruiter access controls. Archiving hides profiles from the default active view and blocks changes and new invitations while preserving their history. Phase 9B provides no automatic retention schedule, hard deletion, anonymization, candidate self-service, or archive reversal. Existing résumé and transcript retention is unchanged. This phase supplies no new export or bulk processing endpoint.

## Local migration and startup

Use [local Docker development](local-docker-development.md) for the isolated PostgreSQL 15 and Redis services and the private backup procedure. From the repository root in PowerShell:

```powershell
.\.venv\Scripts\python.exe dev\hirepilot.py migrate
.\.venv\Scripts\python.exe dev\hirepilot.py serve
```

Start the React development server from a second PowerShell window.

```powershell
Set-Location frontend_react
$env:HIREPILOT_API_TARGET = 'http://127.0.0.1:8000'
npm.cmd run dev -- --port 5173 --strictPort
```

The ordinary local launcher keeps AI and email providers disabled and turns off HTTP access logging to keep candidate bearer links out of local logs. Test browser flows use deterministic providers and synthetic values in a private schema on `hirepilot_test`. The live pilot remains separately gated.

## Verification results

Migration `0005` passed on isolated test schemas before being applied to `hirepilot_dev` at `127.0.0.1:5433`. The PostgreSQL 15 archive passed catalog and full-decode verification, and the private Windows copy matched its SHA-256 checksum. Before-and-after row fingerprints matched for all existing data. Repeating the migration left the ledger unchanged. The four new tables start empty, with 25 validated constraints and 11 valid indexes. The existing job and session tables also gained validated owner-reference keys. The application interview progress trigger is enabled.

The complete backend suite passed 258 tests, including PostgreSQL and Redis integration. All 13 Vitest tests, 22 mocked Playwright tests, and three full-stack browser tests passed. The new full-stack case creates a profile, associates an application to a job, issues an invitation, completes a deterministic interview, records a distinct recruiter decision, and opens the assessment report. Strict TypeScript and the production build passed. Vite reported a non-blocking 500 kB threshold warning for the 520 kB entry chunk.
