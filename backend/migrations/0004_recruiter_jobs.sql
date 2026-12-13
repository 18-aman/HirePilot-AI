CREATE TABLE recruiter_jobs (
    id UUID PRIMARY KEY,
    recruiter_id VARCHAR NOT NULL REFERENCES recruiters(id),
    title VARCHAR(250) NOT NULL CHECK (btrim(title) <> ''),
    department VARCHAR(120) NOT NULL DEFAULT '',
    employment_type VARCHAR(20) NOT NULL CHECK (employment_type IN ('full_time','part_time','contract','internship','temporary')),
    experience_requirements VARCHAR(500) NOT NULL DEFAULT '',
    location VARCHAR(160) NOT NULL DEFAULT '',
    work_arrangement VARCHAR(12) NOT NULL CHECK (work_arrangement IN ('onsite','hybrid','remote')),
    description TEXT NOT NULL CHECK (length(btrim(description)) BETWEEN 1 AND 50000),
    required_skills JSONB NOT NULL CHECK (jsonb_typeof(required_skills) = 'array' AND jsonb_array_length(required_skills) <= 30),
    competencies JSONB NOT NULL CHECK (jsonb_typeof(competencies) = 'array' AND jsonb_array_length(competencies) BETWEEN 1 AND 5),
    difficulty VARCHAR(12) NOT NULL CHECK (difficulty IN ('foundational','intermediate','advanced')),
    duration_minutes INTEGER NOT NULL CHECK (duration_minutes BETWEEN 10 AND 120),
    status VARCHAR(8) NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','active','closed','archived')),
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (id, recruiter_id)
);

CREATE INDEX recruiter_jobs_owner_recent_idx ON recruiter_jobs (recruiter_id, updated_at DESC, id);
CREATE INDEX recruiter_jobs_owner_status_idx ON recruiter_jobs (recruiter_id, status, updated_at DESC, id);

CREATE TABLE job_interviews (
    session_id VARCHAR PRIMARY KEY REFERENCES candidate_sessions(session_id),
    job_id UUID NOT NULL,
    recruiter_id VARCHAR NOT NULL,
    job_version INTEGER NOT NULL CHECK (job_version > 0),
    configuration JSONB NOT NULL CHECK (jsonb_typeof(configuration) = 'object'),
    FOREIGN KEY (job_id, recruiter_id) REFERENCES recruiter_jobs(id, recruiter_id)
);

CREATE INDEX job_interviews_job_idx ON job_interviews (job_id, recruiter_id);

CREATE FUNCTION reject_job_interview_changes() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Job interview snapshots are immutable';
END;
$$;

CREATE TRIGGER job_interviews_immutable BEFORE UPDATE OR DELETE ON job_interviews
    FOR EACH ROW EXECUTE FUNCTION reject_job_interview_changes();
