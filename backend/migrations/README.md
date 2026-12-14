# Interview-state migration

The FastAPI lifespan runs versioned migrations before serving requests. A PostgreSQL advisory transaction lock serializes startup migrations across workers. The runner records completed versions in `hirepilot_schema_migrations` in the same transaction as the DDL. The application role needs permission to create the new table, index, and migration ledger and to read and write the relevant tables.

`0001_interview_states.sql` adds a table keyed to the existing candidate session. It does not rewrite historical transcripts or candidate records. The first durable snapshot is created when an interview starts under Phase 4. Phase 3 interviews that were already active used worker memory, so let those interviews finish before replacing Phase 3 workers. Existing finalized reports stay available.

`0003_phase8f_pilot.sql` adds the optional pilot authorization and reservation ledger. Schema installation leaves the pilot offline. Keep these rows across application restarts and rollbacks to preserve the one-interview limit and request debits.

`0004_recruiter_jobs.sql` adds recruiter-owned jobs and immutable invitation configuration snapshots. Unlinked candidate sessions remain valid and historical records need no backfill. Leave the new tables in place when rolling back the application to preserve job ownership, links, and interview settings.

`0005_candidate_applications.sql` adds recruiter-owned candidate profiles, applications, session links, and a timestamped status ledger. Old invitations and reports remain accessible through the existing interview history. There is no inferred identity backfill.

`0006_recruiter_review.sql` adds private recruiter notes, tags, and activity. Decision reasons and actor references are nullable extensions to the existing application status history.

## Rollback

If migration fails, PostgreSQL rolls back the transaction and no applied version is recorded. Investigate the failure before resuming startup.

After a successful deployment, roll back the application independently of the additive schema. Pause new interviews and let active Phase 4 sessions finish before running a Phase 3 worker. Leave the state table and migration ledger in place. Phase 3 cannot read or replay active Phase 4 snapshots and must not serve the same interview traffic while Phase 4 workers are active. If a rollback must occur with active sessions, keep the snapshots intact for Phase 4 recovery. The original Phase 3 automatic deletion job needs to remain disabled if the deployment's policy is to retain historical records.

Phase 4 finalizes expired durable sessions instead of deleting old candidate rows. Choose a separate retention policy if records must be removed.
