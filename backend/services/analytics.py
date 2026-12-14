"""Owner-scoped recruitment aggregates and explicitly selected assessment evidence."""

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
import json
import math
import re
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import bindparam, text

from .jobs import DB, Owner, owned_job


router = APIRouter(prefix='/recruiter')
REPORT_REF = "encode(sha256(convert_to(s.session_id,'UTF8')),'hex')"
PAGE = 20
SCOPE = '''
WITH owned_jobs AS (SELECT * FROM recruiter_jobs WHERE recruiter_id=:owner AND (:job IS NULL OR id=:job)),
apps AS (SELECT a.* FROM job_applications a JOIN owned_jobs j ON j.id=a.job_id
    WHERE a.recruiter_id=:owner AND a.applied_at>=:start AND a.applied_at<:end),
sessions AS (SELECT s.session_id,s.status,s.created_at,i.started_at,l.job_id
    FROM candidate_sessions s LEFT JOIN job_interviews l ON l.session_id=s.session_id AND l.recruiter_id=:owner
    LEFT JOIN interview_states i ON i.session_id=s.session_id
    WHERE s.recruiter_id=:owner AND s.created_at>=:start AND s.created_at<:end AND (:job IS NULL OR l.job_id=:job))
'''


def period(owner, job, start, end):
    end = end or datetime.now(timezone.utc).date()
    start = start or date.fromordinal(max(1, end.toordinal() - 29))
    if not 0 <= (end - start).days < 366 or end == date.max:
        raise HTTPException(422, 'Select an inclusive date range of 1–366 days.')
    return {'owner': owner, 'job': job, 'start': datetime.combine(start, datetime.min.time(), timezone.utc),
            'end': datetime.combine(end + timedelta(days=1), datetime.min.time(), timezone.utc)}


@router.get('/analytics')
def dashboard(db: DB, owner: Owner, start: date | None = None, end: date | None = None,
              job_id: UUID | None = None, offset: Annotated[int, Query(ge=0, le=1000000)] = 0):
    if job_id:
        owned_job(db, owner.id, job_id)
    p = period(owner.id, job_id, start, end)
    metrics = dict(db.execute(text(SCOPE + '''SELECT
        (SELECT count(*) FROM owned_jobs) AS total_jobs,
        (SELECT count(*) FROM owned_jobs WHERE status='active') AS active_jobs,
        (SELECT count(*) FROM candidate_profiles c WHERE c.recruiter_id=:owner
            AND (:job IS NULL OR EXISTS (SELECT 1 FROM apps a WHERE a.candidate_id=c.id))) AS candidates,
        (SELECT count(*) FROM apps) AS applications,
        count(*) AS invitations, count(started_at) AS initialized,
        count(*) FILTER (WHERE status='COMPLETED') AS completed,
        count(*) FILTER (WHERE status='COMPLETED' AND started_at IS NOT NULL) AS completed_with_start,
        count(*) FILTER (WHERE status IN ('COMPLETED','INCOMPLETE') AND started_at IS NULL) AS terminal_missing_start
        FROM sessions'''), p).mappings().one())
    stages = dict.fromkeys(('no_decision', 'under_review', 'shortlisted', 'rejected', 'withdrawn'), 0)
    stages.update(db.execute(text(SCOPE + '''SELECT coalesce(decision,'no_decision'),count(*) FROM apps GROUP BY 1'''), p).all())
    metrics['completion_rate'] = metrics['completed_with_start'] / metrics['initialized'] if metrics['initialized'] else None
    jobs = db.execute(text(SCOPE + ''' , application_totals AS (
        SELECT job_id,count(*) AS applications,count(DISTINCT candidate_id) AS candidates,
            count(*) FILTER (WHERE decision='shortlisted') AS shortlisted FROM apps GROUP BY job_id
    ), interview_totals AS (SELECT job_id,count(*) AS invitations,count(started_at) AS initialized,
        count(*) FILTER (WHERE status='COMPLETED') AS completed FROM sessions GROUP BY job_id)
    SELECT j.id,j.title,j.status,coalesce(a.applications,0) AS applications,coalesce(a.candidates,0) AS candidates,
        coalesce(a.shortlisted,0) AS shortlisted,coalesce(s.invitations,0) AS invitations,
        coalesce(s.initialized,0) AS initialized,coalesce(s.completed,0) AS completed
    FROM owned_jobs j LEFT JOIN application_totals a ON a.job_id=j.id LEFT JOIN interview_totals s ON s.job_id=j.id
    ORDER BY j.updated_at DESC,j.id LIMIT :limit OFFSET :offset'''), {**p, 'limit': PAGE + 1, 'offset': offset}).mappings().all()
    events = db.execute(text('''SELECT (h.occurred_at AT TIME ZONE 'UTC')::date AS day,count(*) AS completed
        FROM application_status_history h JOIN job_applications a ON a.id=h.application_id
        WHERE a.recruiter_id=:owner AND (:job IS NULL OR a.job_id=:job) AND h.status='interview_completed'
        AND h.occurred_at>=:start AND h.occurred_at<:end GROUP BY 1 ORDER BY 1'''), p).mappings().all()
    activity = db.execute(text('''WITH events AS (
        SELECT a.candidate_id,a.job_id,a.id AS application_id,h.occurred_at,h.status AS event,h.id,0 AS source
        FROM application_status_history h JOIN job_applications a ON a.id=h.application_id WHERE a.recruiter_id=:owner
          AND (:job IS NULL OR a.job_id=:job) AND h.occurred_at>=:start AND h.occurred_at<:end
        UNION ALL SELECT r.candidate_id,a.job_id,r.application_id,r.occurred_at,r.event,r.id,1
        FROM recruiter_review_activity r LEFT JOIN job_applications a ON a.id=r.application_id AND a.recruiter_id=:owner
        WHERE r.recruiter_id=:owner AND (:job IS NULL OR a.job_id=:job) AND r.occurred_at>=:start AND r.occurred_at<:end
    ) SELECT candidate_id,job_id,application_id,occurred_at,event FROM events ORDER BY occurred_at DESC,source DESC,id DESC LIMIT 12'''), p).mappings().all()
    return {'start': p['start'].date(), 'end': (p['end'] - timedelta(days=1)).date(), 'metrics': metrics,
            'stages': stages, 'jobs': [dict(row) for row in jobs[:PAGE]], 'more_jobs': len(jobs) > PAGE,
            'trend': [dict(row) for row in events], 'activity': [dict(row) for row in activity]}


def numeric(value):
    return value if type(value) in (int, float) and 0 <= value <= 10 and math.isfinite(value) else None


def overall(score):
    if isinstance(score, str) and re.fullmatch(r'(?:[0-9]|10)(?:\.\d+)?/10', score):
        return numeric(float(score[:-3]))
    return None


def turn_scores(transcript):
    for turn in transcript if isinstance(transcript, list) else ():
        if not isinstance(turn, dict):
            continue
        evaluation = turn.get('evaluation')
        mark = evaluation if isinstance(evaluation, dict) else {}
        method = turn.get('scoring_method') or mark.get('evaluation_method')
        version = turn.get('scoring_version') or mark.get('evaluator_version') or turn.get('interview_evaluator_version')
        method = method if isinstance(method, str) else 'unknown'
        version = version if isinstance(version, str) else 'unknown'
        yield turn, mark, method, version, numeric(mark.get('technical_correctness_rating'))


@router.get('/analytics/assessments')
def assessments(db: DB, owner: Owner, start: date | None = None, end: date | None = None, job_id: UUID | None = None,
                offset: Annotated[int, Query(ge=0, le=1000000)] = 0):
    if job_id:
        owned_job(db, owner.id, job_id)
    p = period(owner.id, job_id, start, end)
    rows = db.execute(text(SCOPE + '''SELECT s.status,c.final_score,c.transcript,s.job_id,j.title,l.job_version,l.configuration,
        i.state->'retrieval_profile' AS retrieval, i.state->'job_configuration' AS job_plan
        FROM sessions s JOIN candidate_sessions c USING (session_id)
        LEFT JOIN job_interviews l ON l.session_id=s.session_id AND l.recruiter_id=:owner
        LEFT JOIN interview_states i ON i.session_id=s.session_id
        LEFT JOIN owned_jobs j ON j.id=s.job_id WHERE s.status IN ('COMPLETED','INCOMPLETE')''')
        .execution_options(yield_per=80), p).mappings()
    coverage = Counter()
    method_turns = Counter()
    groups = defaultdict(lambda: {'overall': Counter(), 'competencies': defaultdict(Counter), 'sessions': 0})
    for row in rows:
        coverage[row['status'].lower()] += 1
        score = overall(row['final_score'])
        coverage['numeric_overall' if score is not None else 'missing_overall'] += 1
        turns = list(turn_scores(row['transcript']))
        coverage['with_transcript' if turns else 'missing_transcript'] += 1
        evaluated = [item for item in turns if item[4] is not None]
        coverage['scored_turns'] += len(evaluated)
        coverage['without_scored_turns'] += int(not evaluated)
        scored_methods = {(method, version) for _, _, method, version, value in evaluated}
        label = ' + '.join(f'{m} / {v}' for m, v in sorted(scored_methods)) or 'Unknown evaluation'
        weights = set()
        for turn, mark, _, _, value in evaluated:
            if turn.get('parent_turn_id') or not isinstance(mark.get('criterion_assessments'), list):
                continue
            for criterion in mark['criterion_assessments']:
                if isinstance(criterion, dict) and isinstance(criterion.get('criterion_id'), str) and type(criterion.get('weight')) is int:
                    weights.add((str(turn.get('competency')), criterion['criterion_id'], criterion['weight']))
        signature = sha256(json.dumps([row['configuration'], row['retrieval'], bool(row['job_plan']), sorted(weights)],
                                      sort_keys=True).encode()).hexdigest()
        group = groups[(str(row['job_id'] or ''), row['title'] or 'Unlinked sessions', row['job_version'] or 0, label, signature, row['status'])]
        group['sessions'] += 1
        linked_configuration = bool(row['job_id'] and row['configuration'])
        if score is not None and linked_configuration and len(scored_methods) == 1 and all('unknown' not in pair for pair in scored_methods):
            group['overall'][str(min(9, int(score)))] += 1
        elif score is not None:
            coverage['overall_excluded_from_distribution'] += 1
        for turn, mark, method, version, value in turns:
            if value is None:
                coverage['unscored_turns' if turn.get('status') == 'unscored' else 'turns_missing_rating'] += 1
                continue
            method_turns[(method, version)] += 1
            criteria = mark.get('criterion_assessments')
            evidence = isinstance(criteria, list) and any(isinstance(item, dict) and item.get('evidence') for item in criteria)
            coverage['scored_with_criterion_evidence' if evidence else 'scored_without_criterion_evidence'] += 1
            if linked_configuration and method != 'unknown' and version != 'unknown' and not turn.get('parent_turn_id') and isinstance(turn.get('competency'), str):
                key = (turn['competency'], method, version)
                group['competencies'][key][str(min(9, int(value)))] += 1
    items = []
    for (job, title, version, evaluation, signature, outcome), group in sorted(groups.items(), key=lambda item: (item[0][1], item[0])):
        items.append({'job_id': job or None, 'title': title, 'job_version': version or None, 'evaluation': evaluation,
                      'configuration_group': signature[:12], 'outcome': outcome, 'sessions': group['sessions'], 'overall': group['overall'],
                      'competencies': [{'name': name, 'method': m, 'version': v, 'bins': bins}
                                       for (name, m, v), bins in sorted(group['competencies'].items())]})
    return {'coverage': coverage, 'methods': [{'method': m, 'version': v, 'turns': count} for (m, v), count in sorted(method_turns.items())],
            'groups': items[offset:offset + PAGE], 'more_groups': len(items) > offset + PAGE}


class Pick(BaseModel):
    model_config = ConfigDict(extra='forbid')
    application_id: UUID
    reference: Annotated[str, StringConstraints(pattern=r'^[a-f0-9]{64}$')] | None = None


class Comparison(BaseModel):
    model_config = ConfigDict(extra='forbid')
    selections: list[Pick] = Field(min_length=1, max_length=4)


@router.get('/jobs/{job_id}/comparison-options')
def comparison_options(job_id: UUID, db: DB, owner: Owner, offset: Annotated[int, Query(ge=0, le=1000000)] = 0):
    owned_job(db, owner.id, job_id)
    rows = db.execute(text('''SELECT a.id,c.id AS candidate_id,c.full_name AS name FROM job_applications a JOIN candidate_profiles c
        ON c.id=a.candidate_id AND c.recruiter_id=a.recruiter_id WHERE a.job_id=:job AND a.recruiter_id=:owner
        ORDER BY a.applied_at DESC,a.id LIMIT :limit OFFSET :offset'''),
        {'job': job_id, 'owner': owner.id, 'limit': PAGE + 1, 'offset': offset}).mappings().all()
    return {'items': [dict(row) for row in rows[:PAGE]], 'more': len(rows) > PAGE}


@router.get('/jobs/{job_id}/comparison-options/{application_id}/attempts')
def comparison_attempts(job_id: UUID, application_id: UUID, db: DB, owner: Owner,
                        offset: Annotated[int, Query(ge=0, le=1000000)] = 0):
    owned_job(db, owner.id, job_id)
    args = {'id': application_id, 'job': job_id, 'owner': owner.id, 'limit': PAGE + 1, 'offset': offset}
    if not db.scalar(text('SELECT 1 FROM job_applications WHERE id=:id AND job_id=:job AND recruiter_id=:owner'), args):
        raise HTTPException(404, 'Application not found for this job.')
    rows = db.execute(text(f'''SELECT {REPORT_REF} AS reference,s.status,s.created_at FROM application_interviews l
        JOIN candidate_sessions s ON s.session_id=l.session_id AND s.recruiter_id=l.recruiter_id
        WHERE l.application_id=:id AND l.job_id=:job AND l.recruiter_id=:owner AND s.status IN ('COMPLETED','INCOMPLETE')
        ORDER BY s.created_at DESC,s.session_id LIMIT :limit OFFSET :offset'''), args).mappings().all()
    return {'items': [dict(row) for row in rows[:PAGE]], 'more': len(rows) > PAGE}


def inspection(row):
    metadata = row['state'] if isinstance(row['state'], dict) else {}
    reports = []
    methods = set()
    weights = defaultdict(set)
    scores = {}
    for turn, mark, method, version, score in turn_scores(row['transcript']):
        competency = turn.get('competency')
        if score is not None:
            methods.add((method, version))
            if isinstance(competency, str) and not turn.get('parent_turn_id'):
                scores[competency] = score
        criteria = mark.get('criterion_assessments')
        evidence = []
        if isinstance(criteria, list):
            for criterion in criteria:
                if not isinstance(criterion, dict):
                    continue
                name, weight = criterion.get('criterion_id'), criterion.get('weight')
                if not turn.get('parent_turn_id') and isinstance(competency, str) and isinstance(name, str) and type(weight) is int:
                    weights[competency].add((name, weight))
                for item in criterion.get('evidence') or ():
                    if isinstance(item, dict) and isinstance(item.get('quote'), str):
                        evidence.append(item['quote'][:500])
        reports.append({'competency': competency if isinstance(competency, str) else None,
                        'question': str(turn.get('question') or '')[:1200], 'answer': str(turn.get('answer') or '')[:1200],
                        'feedback': str(mark.get('feedback') or '')[:1000], 'criterion_evidence': evidence[:8],
                        'status': str(turn.get('status') or 'unknown'), 'score': score})
    strategy = ('Recruiter-configured competencies' if metadata.get('job_configuration') else
                'Reviewed retrieval' if metadata.get('retrieval_profile') else 'Unknown')
    return {'reference': row['reference'], 'status': row['status'], 'created_at': row['created_at'],
            'issued_role': row['role_name'], 'description_fingerprint': sha256(row['job_description'].encode()).hexdigest(),
            'score': overall(row['final_score']), 'configuration': row['configuration'], 'job_version': row['job_version'],
            'methods': [list(pair) for pair in sorted(methods)], 'strategy': strategy,
            'weights': {key: sorted(value) for key, value in weights.items()}, 'competencies': scores,
            'evidence': reports[:30], 'more_evidence': len(reports) > 30}


@router.post('/jobs/{job_id}/comparison')
def compare(job_id: UUID, body: Comparison, db: DB, owner: Owner):
    owned_job(db, owner.id, job_id)
    ids = [pick.application_id for pick in body.selections]
    if len(set(ids)) != len(ids):
        raise HTTPException(422, 'Select each application at most once.')
    params = {'job': job_id, 'owner': owner.id, 'ids': ids}
    applications = {row['id']: dict(row) for row in db.execute(text('''SELECT a.id,c.id AS candidate_id,c.full_name AS name,a.decision
        FROM job_applications a JOIN candidate_profiles c ON c.id=a.candidate_id AND c.recruiter_id=a.recruiter_id
        WHERE a.id IN :ids AND a.job_id=:job AND a.recruiter_id=:owner''').bindparams(bindparam('ids', expanding=True)), params).mappings()}
    if len(applications) != len(ids):
        raise HTTPException(404, 'Application not found for this job.')
    references = [pick.reference for pick in body.selections if pick.reference]
    attempts = {}
    if references:
        # Filter using the existing session UUID internally and emit only the report hash.
        rows = db.execute(text(f'''SELECT l.application_id,{REPORT_REF} AS reference,s.status,s.created_at,s.final_score,s.role_name,s.job_description,
            s.transcript,i.state,j.configuration,j.job_version FROM application_interviews l
            JOIN candidate_sessions s ON s.session_id=l.session_id AND s.recruiter_id=l.recruiter_id
            JOIN job_interviews j ON j.session_id=l.session_id AND j.recruiter_id=l.recruiter_id
            LEFT JOIN interview_states i ON i.session_id=l.session_id
            WHERE l.application_id IN :ids AND l.recruiter_id=:owner AND l.job_id=:job
                AND s.status IN ('COMPLETED','INCOMPLETE') AND {REPORT_REF} IN :refs''')
            .bindparams(bindparam('ids', expanding=True), bindparam('refs', expanding=True)), {**params, 'refs': references}).mappings()
        attempts = {(row['application_id'], row['reference']): inspection(row) for row in rows}
    notes = defaultdict(list)
    for row in db.execute(text('''SELECT a.id,n.body,n.created_at,n.application_id FROM job_applications a
        CROSS JOIN LATERAL (SELECT body,created_at,application_id FROM recruiter_notes n
            WHERE n.recruiter_id=a.recruiter_id AND n.candidate_id=a.candidate_id AND NOT n.archived
            AND (n.application_id IS NULL OR n.application_id=a.id) ORDER BY n.created_at DESC,n.id LIMIT 10) n
        WHERE a.id IN :ids AND a.recruiter_id=:owner AND a.job_id=:job''').bindparams(bindparam('ids', expanding=True)), params).mappings():
        notes[row['id']].append({'body': row['body'], 'created_at': row['created_at'], 'application_specific': row['application_id'] is not None})
    items = []
    for pick in body.selections:
        attempt = attempts.get((pick.application_id, pick.reference))
        if pick.reference and attempt is None:
            raise HTTPException(404, 'Completed or incomplete interview not found for this application.')
        items.append({**applications[pick.application_id], 'attempt': attempt, 'notes': notes[pick.application_id]})
    chosen = [item['attempt'] for item in items if item['attempt']]
    checks = {'configuration': 'Interview settings differ', 'description_fingerprint': 'Issued job descriptions differ',
              'methods': 'Scoring methods or evaluator versions differ',
              'strategy': 'Question strategies differ', 'weights': 'Persisted competency weighting differs'}
    warnings = [message for key, message in checks.items()
                if len({json.dumps(attempt[key], sort_keys=True) for attempt in chosen}) > 1]
    if any(not item['attempt'] or not item['attempt']['methods'] or item['attempt']['score'] is None or
           item['attempt']['strategy'] == 'Unknown' or any('unknown' in pair for pair in item['attempt']['methods']) for item in items):
        warnings.append('Some selected applications have missing assessment or configuration information')
    return {'items': items, 'warnings': warnings}
