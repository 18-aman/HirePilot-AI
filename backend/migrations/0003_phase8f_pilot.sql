CREATE TABLE phase8f_pilot (
    pilot_id VARCHAR PRIMARY KEY CHECK (pilot_id = 'phase8f.1-text-v1'),
    session_id VARCHAR NOT NULL UNIQUE REFERENCES candidate_sessions(session_id),
    state VARCHAR NOT NULL CHECK (state IN ('active', 'halted')),
    minute_tokens INTEGER NOT NULL CHECK (minute_tokens BETWEEN 1 AND 8000),
    minute_requests INTEGER NOT NULL CHECK (minute_requests BETWEEN 1 AND 30),
    activated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE phase8f_reservations (
    pilot_id VARCHAR NOT NULL REFERENCES phase8f_pilot(pilot_id),
    stage VARCHAR NOT NULL,
    attempt INTEGER NOT NULL CHECK (attempt > 0),
    input_units INTEGER NOT NULL CHECK (input_units BETWEEN 0 AND 60000),
    completion_tokens INTEGER NOT NULL CHECK (completion_tokens BETWEEN 0 AND 8896),
    audio_seconds DOUBLE PRECISION CHECK (audio_seconds > 0 AND audio_seconds <= 45),
    reserved_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    sent_at TIMESTAMPTZ,
    PRIMARY KEY (pilot_id, stage, attempt)
);
