"""Server-controlled, opt-in candidate voice policy. Invitation IDs stay private."""

from dataclasses import dataclass


@dataclass(frozen=True)
class CandidateVoicePolicy:
    speech: str
    thinking_seconds: int
    company: str
    accommodations: frozenset[str]

    @classmethod
    def from_environment(cls, env):
        speech = env.get('HIREPILOT_CANDIDATE_VOICE', 'off')
        if speech == 'off':
            return None
        if speech not in ('local', 'server', 'fixture'):
            raise ValueError('Unsupported candidate voice provider.')
        thinking = int(env.get('HIREPILOT_THINKING_SECONDS', '15'))
        if not 10 <= thinking <= 20:
            raise ValueError('Thinking time must be 10–20 seconds.')
        return cls(speech, thinking, env.get('HIREPILOT_INTERVIEW_COMPANY', '').strip()[:120],
                   frozenset(value.strip() for value in env.get('HIREPILOT_ACCESSIBLE_INVITATIONS', '').split(',') if value.strip()))

    def requires_devices(self, session_id):
        return session_id not in self.accommodations

    def public(self, session_id, duration_minutes):
        return {'mode': 'proctored' if self.requires_devices(session_id) else 'accessible', 'speech': self.speech,
                'thinking_seconds': self.thinking_seconds, 'duration_minutes': duration_minutes,
                'max_answer_seconds': 120, 'company': self.company}
