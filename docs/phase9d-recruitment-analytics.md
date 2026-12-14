# Phase 9D · Recruitment analytics and candidate comparison

The recruiter overview adds persisted recruitment and assessment analytics. Job Details links to a comparison workspace where a recruiter manually selects up to four applications for that job and chooses individual interview attempts. No model calls or generated recommendations are involved.

## Metric definitions

Dates are inclusive UTC calendar days. The default is today and the previous 29 days. The API accepts at most 366 days. The optional job filter applies owner validation and excludes sessions without a persisted link to that job. Date filters use the timestamp appropriate to each measure.

| Metric | Definition |
|---|---|
| Total and active jobs | Current owner-scoped job counts. Active uses the current `active` status. The job filter applies, and the date filter does not affect these counts. |
| Unique candidate profiles | Current owner-scoped profiles, including archived profiles. With a job filter, distinct candidates with an application for that job in the selected application-date range. A profile appears once even when it has multiple applications. |
| Applications and recruitment stages | Applications whose `applied_at` is in the range, grouped by the current recruiter decision. `No decision` is distinct from `under_review`. Decisions can change after the cohort ends. |
| Invitations issued | Candidate session rows whose `created_at` is in the range, regardless of delivery outcome. Repeat attempts count individually. Unlinked sessions appear in the unfiltered view. |
| Initialized and completed | Within the invitation cohort, an initialization requires a persisted `interview_states.started_at`. Completion counts rows currently marked `COMPLETED`. `INCOMPLETE` is a separate assessment outcome. |
| Completion rate | Completed invitations with a recorded start divided by all invitations with a recorded start. A zero denominator produces an unavailable value. Finished records missing a start are shown as a coverage gap. |
| Completion trend | Counts actual `interview_completed` events by UTC day of `occurred_at`, independently of the invitation cohort. It covers linked applications with persisted completion history. A day is absent when there are no recorded completion events, and no date is inferred for a historical completion without one. |
| Job summaries | Per-job cohort counts for distinct profiles, applications, shortlist decisions, invitations, starts, and completions. |
| Recent activity | At most 12 persisted application-status and review-event summaries in the window. The feed omits note text, decision reasons, and tag contents. |

## Assessment distributions and evidence

Assessment analytics uses finished attempts in the invitation cohort. `COMPLETED` and `INCOMPLETE` are separate groups. A numeric overall score must match the persisted `/10` form. Competency distributions use scored primary turns. Follow-up ratings contribute to evaluator and evidence coverage counts, not primary distributions. Scores from 0 through 10 are grouped into unit-wide buckets, with both 9 and 10 in the last bucket. Missing scores receive no numeric bucket. Coverage distinguishes an absent transcript, absent overall score, explicit unscored turns, missing ratings, and absence of persisted criterion evidence. Original scoring may have answer text without structured criterion evidence, which is not a claim about assessment quality.

The dashboard segregates cohorts by job ID and issued job version, outcome, observed method and evaluator version, and a signature of the stored configuration, retrieval profile, and criterion weights. Unlinked or unknown-provenance scores contribute to coverage, and numeric distribution inclusion requires a linked configuration and identifiable evaluator. A session with mixed evaluators is excluded from the overall distribution. Its scored primary turns can still appear in method/version-specific distributions. These counts describe stored reports and make no accuracy or validity claims.

## Authenticated APIs and routes

| Endpoint | Result |
|---|---|
| `GET /recruiter/analytics?start=&end=&job_id=&offset=` | Summary metrics, decisions, dated completion history, recent activity, and up to 20 job summaries. Empty or omitted filters use their documented defaults. |
| `GET /recruiter/analytics/assessments?start=&end=&job_id=&offset=` | Assessment coverage, scored-turn evaluator distribution, and up to 20 compatible cohort groups. |
| `GET /recruiter/jobs/{job_id}/comparison-options?offset=` | Pages through that job's recruiter-owned applications. |
| `GET /recruiter/jobs/{job_id}/comparison-options/{application_id}/attempts?offset=` | Pages through completed and incomplete attempts, using non-bearer report hashes. |
| `POST /recruiter/jobs/{job_id}/comparison` | Accepts `{selections:[{application_id, reference}]}`. A null reference explicitly selects no assessment. Accepts at most four distinct applications. Revalidates the job, application, and attempt relationship. |

The overview is `/app/`. Comparison is `/app/jobs/:id/compare`. It shows the issued role, configuration, recorded duration and competencies, evaluation method/version and criterion weights, excerpts from assessment evidence, the current human decision, and up to ten recent active candidate/application notes. The existing report route supplies the full assessment. Assessment excerpts are bounded to 30 turns, and the comparison links to the full report for omitted material. The comparison does not infer scores or automatically select the latest or highest-scoring attempt. It warns when known configurations, weighting, methods, versions, or strategies differ, or coverage is incomplete.

The new API never returns invitation tokens, résumés, phone numbers, or email addresses. Raw notes are returned only for explicitly selected, owner-validated applications. Analytics and candidate selection use minimal identifiers and authorized links. The existing legacy interview workflow and report access controls are unchanged.

## Database and performance

Phase 9D reads existing tables and adds no migrations or analytics copies. PostgreSQL produces dashboard counts and grouped job summaries. Assessment reads stream the selected date cohort in batches before aggregating compatible buckets. Comparison batches the selected applications and reports, and bounds note lookups per selection. Job summaries, assessment groups, applications, and attempts use pages of 20. Measurements use isolated synthetic data only and do not establish production capacity.

The local probe used PostgreSQL 15 on `hirepilot_test` in a rollback-only schema. It seeded 12 jobs, 1,200 profiles, 2,400 applications, 1,600 interview attempts, and 1,200 dated completion events. Seven timed calls per endpoint followed one warm-up. Timings include Python aggregation and local database access, and exclude HTTP and rendering.

| Read | Median | Observed range |
|---|---:|---:|
| Dashboard | 76.62 ms | 51.74–168.04 ms |
| Assessment aggregates | 185.11 ms | 145.61–271.04 ms |

Existing primary keys, owner/job indexes, and application/interview link indexes support these queries. No additional index or persisted rollup was justified by this probe. Assessment pagination still scans the bounded date cohort to build consistent distributions. Larger workspaces, varying transcript lengths, cold caches, and concurrent traffic were outside the measurement.

## Verification

The complete backend suite passed 263 tests, including PostgreSQL and Redis integration. All 14 Vitest tests, 22 mocked Playwright tests, and five full-stack browser tests passed. The new browser test covers persisted overview metrics, manual same-job selection, explicit attempt selection, missing assessment coverage, keyboard focus and overflow at 390 px, and full report navigation. Strict TypeScript validation and the production build passed. Vite reported a non-blocking warning for the approximately 556 kB minified entry bundle.

The isolated development database remained on migrations `0001` through `0006`. Phase 9D runs without adding tables or migrating data. Live AI and email remained disabled. The browser team workflow uses deterministic providers and synthetic fixtures in `hirepilot_test`.
