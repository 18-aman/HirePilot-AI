from types import SimpleNamespace

import numpy as np

from backend.services import proctor_vision


def test_frame_observations_distinguish_profiles_from_multiple_faces(monkeypatch):
    frame = np.zeros((80, 80, 3), dtype=np.uint8)
    face = (10, 10, 35, 35)
    frontal = [[], [], [face], [face, (45, 10, 35, 35)]]
    profiles = [[], [face], [], []]
    monkeypatch.setattr(proctor_vision, "face_cascade", SimpleNamespace(
        detectMultiScale=lambda *args, **kwargs: frontal.pop(0),
    ))
    monkeypatch.setattr(proctor_vision, "profile_cascade", SimpleNamespace(
        empty=lambda: False,
        detectMultiScale=lambda *args, **kwargs: profiles.pop(0),
    ))

    assert proctor_vision.analyze_frame(frame)["flags"] == ["FACE_PROFILE_OBSERVED"]
    assert proctor_vision.analyze_frame(frame)["flags"] == ["NO_FACE_OBSERVED"]
    assert proctor_vision.analyze_frame(frame)["flags"] == []
    assert proctor_vision.analyze_frame(frame)["flags"] == ["MULTIPLE_FACES_OBSERVED"]
