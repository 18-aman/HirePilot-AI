CREATE TABLE interview_states (
    session_id VARCHAR PRIMARY KEY REFERENCES candidate_sessions (session_id) ON DELETE CASCADE,
    state JSONB,
    version BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0),
    started_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    lease_owner VARCHAR(32),
    lease_until TIMESTAMPTZ,
    CHECK ((lease_owner IS NULL) = (lease_until IS NULL)),
    CHECK ((started_at IS NULL) = (expires_at IS NULL))
);

CREATE INDEX interview_states_expires_at_idx ON interview_states (expires_at)
    WHERE expires_at IS NOT NULL;
