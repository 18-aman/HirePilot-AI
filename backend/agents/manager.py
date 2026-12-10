from contextlib import contextmanager
from threading import Lock


class InterviewStateManager:
    """Process-local interview state and per-session serialization."""

    def __init__(self):
        self.sessions = {}
        self._locks = {}
        self._registry_lock = Lock()

    @contextmanager
    def lock(self, session_id):
        with self._registry_lock:
            lock, users = self._locks.get(session_id, (None, 0))
            if lock is None:
                lock = Lock()
            self._locks[session_id] = (lock, users + 1)
        try:
            with lock:
                yield
        finally:
            with self._registry_lock:
                _, users = self._locks[session_id]
                if users == 1:
                    del self._locks[session_id]
                else:
                    self._locks[session_id] = (lock, users - 1)

    def get_state(self, session_id):
        return self.sessions.get(session_id)

    def save(self, session_id, state):
        self.sessions[session_id] = state


state_manager = InterviewStateManager()
