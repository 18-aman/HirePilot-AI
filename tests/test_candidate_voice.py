import pytest

from backend.services.candidate_voice import CandidateVoicePolicy


def test_voice_is_opt_in_with_a_private_accessibility_allowlist():
    assert CandidateVoicePolicy.from_environment({}) is None
    policy = CandidateVoicePolicy.from_environment({
        "HIREPILOT_CANDIDATE_VOICE": "local",
        "HIREPILOT_ACCESSIBLE_INVITATIONS": "private-id",
        "HIREPILOT_INTERVIEW_COMPANY": "Synthetic Studio",
    })
    assert policy.public("ordinary-id", 40) == {
        "mode": "proctored", "speech": "local", "thinking_seconds": 15,
        "duration_minutes": 40, "max_answer_seconds": 120, "company": "Synthetic Studio",
    }
    alternative = policy.public("private-id", 25)
    assert alternative["mode"] == "accessible"
    assert alternative["duration_minutes"] == 25
    assert "private-id" not in repr(alternative)


@pytest.mark.parametrize("thinking_seconds", ["9", "21", "bad"])
def test_invalid_thinking_time_fails_at_startup(thinking_seconds):
    with pytest.raises(ValueError):
        CandidateVoicePolicy.from_environment({
            "HIREPILOT_CANDIDATE_VOICE": "local",
            "HIREPILOT_THINKING_SECONDS": thinking_seconds,
        })
