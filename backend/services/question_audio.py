import asyncio
from pathlib import Path

from redis import Redis, RedisError
from redis.backoff import NoBackoff
from redis.retry import Retry


class QuestionAudio:
    """Cache temporary rendered speech. Interview data and ownership stay in PostgreSQL."""

    ttl_seconds = 900
    max_cached_bytes = 512 * 1024

    def __init__(self, synthesizer, cache=None):
        self.synthesizer = synthesizer
        self.cache = cache

    @classmethod
    def from_url(cls, synthesizer, url):
        client = Redis.from_url(url, socket_timeout=0.25, socket_connect_timeout=0.25,
                                retry=Retry(NoBackoff(), 0)) if url else None
        return cls(synthesizer, client)

    def render(self, session_id, turn):
        key = f"hirepilot:question-audio:v1:{session_id}:{turn['turn_id']}"
        if self.cache is not None:
            try:
                cached = self.cache.get(key)
                if cached:
                    return cached
            except RedisError:
                pass

        async def synthesize():
            return await asyncio.wait_for(self.synthesizer.generate_audio(turn["question"]), timeout=12)

        path = Path(asyncio.run(synthesize()))
        try:
            audio = path.read_bytes()
        finally:
            path.unlink(missing_ok=True)
        if self.cache is not None and 0 < len(audio) <= self.max_cached_bytes:
            try:
                self.cache.setex(key, self.ttl_seconds, audio)
            except RedisError:
                pass
        return audio
