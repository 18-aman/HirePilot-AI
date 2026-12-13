# Phase 9A · Job Management

Recruiters can create and manage job openings, set the interview plan, and invite candidates from active jobs. Each job belongs to the authenticated recruiter. The workspace reads jobs and interview activity directly from PostgreSQL.

## Data and interview behavior

Before Phase 9A, candidate sessions held the role and job description. The original LangGraph strategy generated competencies at initiation, and the workflow assigned a 40-minute deadline. Migration `0004_recruiter_jobs` adds `recruiter_jobs` for editable job data and `job_interviews` for the one-to-one link from an invitation to an immutable configuration snapshot. The candidate session remains the source for its issued role and description, so those values need no second copy. The snapshot holds the job version, skills, ordered competencies, difficulty, and duration. Previous invitations, interview states, reports, and pilot records need no backfill.

Job-linked interviews use the configured competencies in order and the configured duration when first started. The original question generator receives skills and difficulty as context. Résumé profiling, follow-up routing, and scorecard evaluation reuse the existing nodes. The explicit plan takes the place of generated strategy and role matching for linked invitations. Existing ad hoc interviews still use the archived original graph and the previously configured retrieval and scoring defaults. Job-linked questions use the original generator independently of experimental retrieval.

## API

All endpoints require the existing recruiter JWT. The API returns `404` for a missing or foreign job. Examples below omit authentication and candidate data.

| Method and path | Contract |
|---|---|
| `POST /recruiter/jobs` | Creates a draft and returns it with `201`. |
| `GET /recruiter/jobs` | Returns `{items,total}`. Optional `q` searches title, department, and location. `status` filters; `limit` defaults to 20 and permits 1–50; `offset` defaults to zero. |
| `GET /recruiter/jobs/{id}` | Returns job details with its current `version`. |
| `PUT /recruiter/jobs/{id}` | Replaces editable fields and requires the current `version`. Stale edits and edits to closed or archived jobs return `409`. |
| `POST /recruiter/jobs/{id}/status` | Takes `{status,version}`. Drafts can activate or archive. Active jobs can close. Closed jobs can archive. Archived jobs are read-only. |
| `GET /recruiter/jobs/{id}/stats` | Counts linked invitations by current state. Returns `invited`, `pending`, `in_progress`, `completed`, and `other`. The last includes incomplete and any unrecognized legacy states. |
| `POST /recruiter/jobs/{id}/invitations` | Takes `{candidate_emails}` and supports `Idempotency-Key`. Persists the candidate, configuration, receipt, and email outbox entry in the same transaction. Only active jobs can issue a new invitation. An explicit retry can retrieve a previously committed batch after closure or archive. |

Job fields include `title`, `department`, `employment_type`, `experience_requirements`, `location`, `work_arrangement`, `description`, `required_skills`, `competencies`, `difficulty`, and `duration_minutes`. The server accepts one to five distinct competencies, up to thirty distinct skills, and a duration of 10–120 minutes. PostgreSQL enforces ownership references, status and range checks, linked-version constraints, and snapshot immutability. Updates lock the owner-scoped row and compare versions. Invitation creation uses the existing recruiter transaction lock and locks the job while checking its status and taking the snapshot. Neither the status API nor the recruiter workspace permanently deletes jobs or interview links.

## Recruiter workspace

- `/app/jobs` supports search, status filters, pagination, and an empty state.
- `/app/jobs/new` and `/app/jobs/:id/edit` use a shared form with validation, saving feedback, and stale-edit recovery.
- `/app/jobs/:id` shows job settings, live database counts, and the applicable status actions.
- `/app/jobs/:id/invite` reuses candidate batching and link handling from the existing invitation page. The job supplies the role and description.

The full-stack test captured the [job detail with a completed interview](phase9a-screenshots/job-detail.png) and the [filtered job list on mobile](phase9a-screenshots/jobs-mobile.png).

## Migration and local startup

Use the isolated Compose services and backup instructions in [local Docker development](local-docker-development.md). Back up the local database before applying the additive migration. From the repository root in PowerShell:

```powershell
.\.venv\Scripts\python.exe dev\hirepilot.py migrate
.\.venv\Scripts\python.exe dev\hirepilot.py serve
```

The ordinary local launcher disables all external interview providers and real email dispatch. In a second PowerShell window:

```powershell
Set-Location frontend_react
$env:HIREPILOT_API_TARGET = 'http://127.0.0.1:8000'
npm.cmd run dev -- --port 5173 --strictPort
```

## Verification and limitations

Migration `0004_recruiter_jobs` was applied to the isolated `hirepilot_dev` at `127.0.0.1:5433` after a verified private PostgreSQL 15 backup. The second run left the ledger unchanged. The two new tables, 18 validated constraints, six indexes, and snapshot immutability trigger were verified. Existing row counts and full-row fingerprints were identical. The offline backend returned `200` from `/keep-alive` and `401` for an unauthenticated Jobs request.

The complete backend suite passed 254 tests, including the PostgreSQL and Redis integration tests. All 12 Vitest tests and 22 mocked Playwright tests passed. Both full-stack Playwright tests passed, covering the legacy invitation flow and a configured job invitation that recovered its original 25-minute plan after the job was edited to 45 minutes. Strict TypeScript validation and the Vite production build passed. Vite reported that the entry chunk slightly exceeds its 500 kB minified-size warning threshold.

The end-to-end browser fixture uses a private synthetic schema on `hirepilot_test`, deterministic provider responses, and disabled email delivery. The archived legacy graph is checksum-pinned by the evaluation suite. The Jobs UI uses page-based search in one recruiter's workspace. Its counts represent invitations and interview outcomes, so multiple legitimate invitations to the same person can contribute multiple rows. Candidate profiles, recruiter notes, ranking, and advanced analytics are outside Phase 9A.
