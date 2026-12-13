"""SQL mappings for the additive job and invitation snapshot migration."""

from sqlalchemy import Column, DateTime, Integer, MetaData, String, Table, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB


metadata = MetaData()
jobs = Table(
    'recruiter_jobs', metadata,
    Column('id', Uuid, primary_key=True), Column('recruiter_id', String), Column('title', String),
    Column('department', String), Column('employment_type', String), Column('experience_requirements', String),
    Column('location', String), Column('work_arrangement', String), Column('description', Text),
    Column('required_skills', JSONB), Column('competencies', JSONB), Column('difficulty', String),
    Column('duration_minutes', Integer), Column('status', String), Column('version', Integer),
    Column('created_at', DateTime(timezone=True)), Column('updated_at', DateTime(timezone=True)),
)

job_interviews = Table(
    'job_interviews', metadata, Column('session_id', String, primary_key=True), Column('job_id', Uuid),
    Column('recruiter_id', String), Column('job_version', Integer), Column('configuration', JSONB),
)
