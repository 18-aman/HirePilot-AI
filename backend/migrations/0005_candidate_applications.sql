CREATE TABLE candidate_profiles (
    id UUID PRIMARY KEY,
    recruiter_id VARCHAR NOT NULL REFERENCES recruiters(id),
    email VARCHAR(254) NOT NULL CHECK (email <> '' AND email = btrim(email) AND email = lower(email)),
    full_name VARCHAR(200) NOT NULL DEFAULT '',
    phone VARCHAR(40) NOT NULL DEFAULT '',
    "current_role" VARCHAR(200) NOT NULL DEFAULT '',
    experience TEXT NOT NULL DEFAULT '' CHECK (length(experience) <= 4000),
    education TEXT NOT NULL DEFAULT '' CHECK (length(education) <= 4000),
    technical_skills JSONB NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(technical_skills) = 'array' AND jsonb_array_length(technical_skills) <= 30),
    archived BOOLEAN NOT NULL DEFAULT false,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (recruiter_id, email),
    UNIQUE (id, recruiter_id)
);
CREATE INDEX candidate_profiles_owner_idx ON candidate_profiles (recruiter_id, archived, updated_at DESC, id);

CREATE TABLE job_applications (
    id UUID PRIMARY KEY,
    recruiter_id VARCHAR NOT NULL,
    candidate_id UUID NOT NULL,
    job_id UUID NOT NULL,
    source VARCHAR(20) NOT NULL CHECK (source IN ('direct','referral','recruiter','job_board','invitation','other')),
    applied_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    decision VARCHAR(20) CHECK (decision IN ('under_review','shortlisted','rejected','withdrawn')),
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    UNIQUE (candidate_id, job_id),
    UNIQUE (id, job_id, recruiter_id),
    FOREIGN KEY (candidate_id, recruiter_id) REFERENCES candidate_profiles(id, recruiter_id),
    FOREIGN KEY (job_id, recruiter_id) REFERENCES recruiter_jobs(id, recruiter_id)
);

ALTER TABLE job_interviews ADD CONSTRAINT job_interviews_session_job_owner_key UNIQUE (session_id, job_id, recruiter_id);
ALTER TABLE candidate_sessions ADD CONSTRAINT candidate_sessions_session_owner_key UNIQUE (session_id, recruiter_id);
CREATE TABLE application_interviews (
    session_id VARCHAR PRIMARY KEY,
    application_id UUID NOT NULL,
    job_id UUID NOT NULL,
    recruiter_id VARCHAR NOT NULL,
    FOREIGN KEY (application_id, job_id, recruiter_id) REFERENCES job_applications(id, job_id, recruiter_id),
    FOREIGN KEY (session_id, job_id, recruiter_id) REFERENCES job_interviews(session_id, job_id, recruiter_id),
    FOREIGN KEY (session_id, recruiter_id) REFERENCES candidate_sessions(session_id, recruiter_id)
);
CREATE INDEX application_interviews_application_idx ON application_interviews (application_id);

CREATE TABLE application_status_history (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    application_id UUID NOT NULL REFERENCES job_applications(id),
    kind VARCHAR(12) NOT NULL CHECK (kind IN ('recruitment','interview')),
    status VARCHAR(30) NOT NULL CHECK (status IN ('new','invited','interview_in_progress','interview_completed',
        'interview_incomplete','under_review','shortlisted','rejected','withdrawn')),
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX application_history_timeline_idx ON application_status_history (application_id, id);

CREATE FUNCTION record_application_interview_progress() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.status IS DISTINCT FROM OLD.status THEN
        INSERT INTO application_status_history(application_id, kind, status)
        SELECT application_id, 'interview', CASE NEW.status WHEN 'IN_PROGRESS' THEN 'interview_in_progress'
            WHEN 'COMPLETED' THEN 'interview_completed' WHEN 'INCOMPLETE' THEN 'interview_incomplete' END
        FROM application_interviews WHERE session_id = NEW.session_id
          AND NEW.status IN ('IN_PROGRESS','COMPLETED','INCOMPLETE');
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER application_interview_progress AFTER UPDATE OF status ON candidate_sessions
    FOR EACH ROW EXECUTE FUNCTION record_application_interview_progress();
