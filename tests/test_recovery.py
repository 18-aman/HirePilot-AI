from types import SimpleNamespace

from redis import ConnectionError as RedisConnectionError

from test_workflow_baseline import score


class SyntheticCache:
    def __init__(self):
        self.values = {}
        self.available = True
        self.ttl = None

    def get(self, key):
        if not self.available:
            raise RedisConnectionError("synthetic Redis outage")
        return self.values.get(key)

    def setex(self, key, ttl, value):
        if not self.available:
            raise RedisConnectionError("synthetic Redis outage")
        self.values[key] = value
        self.ttl = ttl


def test_cached_question_audio_regenerates_without_changing_interview_state(app):
    turn_id = app.seed()["active_turn_id"]
    cache = SyntheticCache()
    app.workflow.audio.cache = cache
    state = app.repository.read(app.db, app.session_id)
    url = app.workflow.resume(app.session_id, app.db)["audio_url"]
    original = app.workflow.audio.synthesizer.generate_audio
    renders = []

    async def synthesize(question):
        renders.append(question)
        return await original(question)

    app.workflow.audio.synthesizer.generate_audio = synthesize
    assert app.http.get(url).content == b"mock"
    assert app.http.get(url).content == b"mock"
    assert len(renders) == 1 and cache.ttl == 900
    cache.values.clear()
    cache.available = False
    assert app.http.get(url).content == b"mock"
    assert len(renders) == 2
    assert app.workflow.resume(app.session_id, app.db)["turn_id"] == turn_id
    assert app.repository.read(app.db, app.session_id) == state


def test_recovery_endpoint_does_not_return_internal_plan_or_scores(app):
    app.seed()
    app.provider.replies[:] = [score(), "Next question?"]
    response = app.answer("Completed answer.")
    restored = app.http.get(f"/session/{app.session_id}/resume")
    assert restored.status_code == 200
    assert restored.headers["cache-control"] == "no-store"
    snapshot = restored.json()
    assert snapshot["turn_id"] == response["turn_id"]
    assert list(snapshot["completed_turns"][0]) == ["turn_id", "question", "answer"]
    assert snapshot["completed_turns"][0]["answer"] == "Completed answer."
    assert "competencies" not in snapshot and "evaluation" not in snapshot
    ended = app.api["record_interview_event"](SimpleNamespace(session_id=app.session_id, event="termination"), app.db)
    assert ended["status"] == "terminated"
    assert app.http.get(snapshot["audio_url"]).status_code == 410
