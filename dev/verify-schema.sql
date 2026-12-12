\set ON_ERROR_STOP on
BEGIN READ ONLY;
SELECT current_database(), current_user, current_setting('server_version') AS postgres_version;
SELECT rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls
FROM pg_roles WHERE rolname = current_user;
SELECT pg_postmaster_start_time() AS server_started_at;
SELECT version, applied_at FROM public.hirepilot_schema_migrations ORDER BY version;
DO $verify$
BEGIN
    IF current_database() <> 'hirepilot_dev' OR current_user <> 'hirepilot_dev' THEN
        RAISE EXCEPTION 'Unexpected development database or role';
    END IF;
    IF EXISTS (SELECT FROM pg_roles WHERE rolname = current_user
               AND (rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls)) THEN
        RAISE EXCEPTION 'Unexpected elevated application role privileges';
    END IF;
    IF EXISTS (
        SELECT FROM unnest(ARRAY['recruiters', 'candidate_sessions', 'interview_states',
                                 'invitation_requests', 'invitation_email_outbox',
                                 'hirepilot_schema_migrations']) AS required(name)
        WHERE to_regclass('public.' || required.name) IS NULL
    ) OR (SELECT count(*) FROM public.hirepilot_schema_migrations
          WHERE version IN ('0001_interview_states', '0002_invitation_outbox')) <> 2 THEN
        RAISE EXCEPTION 'Required development schema or migration versions are missing';
    END IF;
    IF EXISTS (
        SELECT FROM unnest(ARRAY['interview_states_expires_at_idx', 'invitation_requests_replay_idx',
                                 'invitation_requests_expiry_idx', 'invitation_email_pending_idx']) AS required(name)
        LEFT JOIN pg_index i ON i.indexrelid = to_regclass('public.' || required.name)
        WHERE i.indisvalid IS DISTINCT FROM true
    ) THEN
        RAISE EXCEPTION 'Required lifecycle index is missing or invalid';
    END IF;
    IF EXISTS (
        SELECT FROM (VALUES
            ('interview_states', 'p', 1), ('interview_states', 'f', 1), ('interview_states', 'c', 3),
            ('invitation_requests', 'p', 1),
            ('invitation_email_outbox', 'p', 1), ('invitation_email_outbox', 'f', 1),
            ('invitation_email_outbox', 'c', 1), ('hirepilot_schema_migrations', 'p', 1)
        ) AS required(relation, constraint_type, minimum_count)
        WHERE (SELECT count(*) FROM pg_constraint
               WHERE conrelid = to_regclass('public.' || required.relation)
               AND contype::text = required.constraint_type
               AND convalidated) < required.minimum_count
    ) THEN
        RAISE EXCEPTION 'Required lifecycle constraints are missing or unvalidated';
    END IF;
END
$verify$;
SELECT conrelid::regclass AS relation, convalidated AS valid, pg_get_constraintdef(oid) AS constraint_definition
FROM pg_constraint
WHERE conrelid IN ('public.recruiters'::regclass, 'public.candidate_sessions'::regclass,
                   'public.interview_states'::regclass, 'public.invitation_requests'::regclass,
                   'public.invitation_email_outbox'::regclass, 'public.hirepilot_schema_migrations'::regclass)
ORDER BY 1, 3;
SELECT tablename, indexdef FROM pg_indexes WHERE schemaname = 'public' ORDER BY tablename, indexname;
COMMIT;
