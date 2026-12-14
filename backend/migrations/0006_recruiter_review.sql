ALTER TABLE job_applications ADD CONSTRAINT applications_candidate_owner_key UNIQUE (id,candidate_id,recruiter_id);
ALTER TABLE application_status_history ADD COLUMN reason VARCHAR(1000);
ALTER TABLE application_status_history ADD COLUMN actor_id VARCHAR REFERENCES recruiters(id);

CREATE TABLE recruiter_notes (
    id UUID PRIMARY KEY, recruiter_id VARCHAR NOT NULL, candidate_id UUID NOT NULL, application_id UUID,
    author_id VARCHAR NOT NULL REFERENCES recruiters(id) CHECK (author_id = recruiter_id),
    body TEXT NOT NULL CHECK (length(btrim(body)) BETWEEN 1 AND 4000),
    archived BOOLEAN NOT NULL DEFAULT false, version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(), updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    FOREIGN KEY (candidate_id,recruiter_id) REFERENCES candidate_profiles(id,recruiter_id),
    FOREIGN KEY (application_id,candidate_id,recruiter_id) REFERENCES job_applications(id,candidate_id,recruiter_id)
);
CREATE INDEX recruiter_notes_candidate_idx ON recruiter_notes(recruiter_id,candidate_id,created_at,id);

CREATE TABLE recruiter_tags (
    id UUID PRIMARY KEY, recruiter_id VARCHAR NOT NULL REFERENCES recruiters(id),
    name VARCHAR(80) NOT NULL CHECK (length(btrim(name)) > 0),
    color VARCHAR(12) CHECK (color IN ('slate','blue','green','purple','amber')),
    archived BOOLEAN NOT NULL DEFAULT false, version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    UNIQUE(id,recruiter_id)
);
CREATE UNIQUE INDEX recruiter_tags_name_idx ON recruiter_tags(recruiter_id,lower(btrim(name)));
CREATE TABLE candidate_tags (
    candidate_id UUID NOT NULL, tag_id UUID NOT NULL, recruiter_id VARCHAR NOT NULL,
    PRIMARY KEY(candidate_id,tag_id),
    FOREIGN KEY(candidate_id,recruiter_id) REFERENCES candidate_profiles(id,recruiter_id),
    FOREIGN KEY(tag_id,recruiter_id) REFERENCES recruiter_tags(id,recruiter_id)
);
CREATE INDEX candidate_tags_filter_idx ON candidate_tags(recruiter_id,tag_id,candidate_id);

CREATE TABLE recruiter_review_activity (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY, recruiter_id VARCHAR NOT NULL, candidate_id UUID NOT NULL,
    application_id UUID, event VARCHAR(24) NOT NULL CHECK (event IN ('note_created','note_edited','note_archived','tag_assigned','tag_removed')),
    detail VARCHAR(80), occurred_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    FOREIGN KEY(candidate_id,recruiter_id) REFERENCES candidate_profiles(id,recruiter_id),
    FOREIGN KEY(application_id,candidate_id,recruiter_id) REFERENCES job_applications(id,candidate_id,recruiter_id)
);
CREATE INDEX recruiter_review_candidate_idx ON recruiter_review_activity(recruiter_id,candidate_id,occurred_at,id);
