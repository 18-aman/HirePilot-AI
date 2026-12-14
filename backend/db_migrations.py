from pathlib import Path

from sqlalchemy import text


MIGRATIONS = ("0001_interview_states", "0002_invitation_outbox", "0003_phase8f_pilot", "0004_recruiter_jobs",
              "0005_candidate_applications", "0006_recruiter_review")
MIGRATION_LOCK = 927_412_077


def upgrade(engine, base_metadata):
    """Bootstrap the original tables and apply additive migrations once per database."""
    with engine.begin() as connection:
        connection.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": MIGRATION_LOCK})
        base_metadata.create_all(bind=connection)
        connection.exec_driver_sql(
            "CREATE TABLE IF NOT EXISTS hirepilot_schema_migrations "
            "(version VARCHAR PRIMARY KEY, applied_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp())"
        )
        applied = set(connection.exec_driver_sql("SELECT version FROM hirepilot_schema_migrations").scalars())
        for version in MIGRATIONS:
            if version in applied:
                continue
            script = (Path(__file__).with_name("migrations") / f"{version}.sql").read_text(encoding="utf-8")
            connection.exec_driver_sql(script)
            connection.execute(text("INSERT INTO hirepilot_schema_migrations (version) VALUES (:version)"),
                               {"version": version})
