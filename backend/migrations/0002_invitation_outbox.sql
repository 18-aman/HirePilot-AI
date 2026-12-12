CREATE TABLE invitation_requests (
    recruiter_id VARCHAR NOT NULL,
    request_key VARCHAR NOT NULL,
    fingerprint VARCHAR(64) NOT NULL,
    session_ids JSONB NOT NULL,
    batch_created_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (recruiter_id, request_key)
);

CREATE INDEX invitation_requests_replay_idx
    ON invitation_requests (recruiter_id, fingerprint, batch_created_at DESC);
CREATE INDEX invitation_requests_expiry_idx ON invitation_requests (expires_at);

CREATE TABLE invitation_email_outbox (
    session_id VARCHAR PRIMARY KEY REFERENCES candidate_sessions(session_id) ON DELETE CASCADE,
    status VARCHAR NOT NULL DEFAULT 'queued'
        CHECK (status IN ('queued', 'submitting', 'provider_accepted', 'delivery_unknown', 'delivery_failed')),
    provider_message_id VARCHAR,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE INDEX invitation_email_pending_idx ON invitation_email_outbox (status, updated_at);
