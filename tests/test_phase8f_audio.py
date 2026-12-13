from io import BytesIO
import subprocess
import wave

import pytest

from dev.phase8f import BudgetExhausted, PilotBudget
from dev.phase8f_audio import MAX_UPLOAD_BYTES, decode_recording, decoder_path
from dev.phase8f_transport import bounded_whisper


def silent_wav(seconds, sample_rate=8000):
    data = BytesIO()
    with wave.open(data, 'wb') as clip:
        clip.setparams((1, 2, sample_rate, 0, 'NONE', 'not compressed'))
        clip.writeframes(b'\x00\x00' * round(seconds * sample_rate))
    return data.getvalue()


@pytest.mark.parametrize(('container', 'options'), [
    ('webm', ['-c:a', 'libopus']), ('ogg', ['-c:a', 'libopus']),
    ('mp4', ['-c:a', 'aac', '-movflags', 'frag_keyframe+empty_moov']),
])
def test_decodes_browser_recording_containers(container, options):
    encoded = subprocess.run([
        str(decoder_path()), '-loglevel', 'error', '-f', 'wav', '-i', 'pipe:0',
        *options, '-f', container, 'pipe:1',
    ], input=silent_wav(2), capture_output=True, check=True, timeout=10).stdout
    normalized, seconds = decode_recording(encoded)
    assert seconds == pytest.approx(2, abs=.2)
    with wave.open(BytesIO(normalized)) as recording:
        assert recording.getnchannels() == 1 and recording.getframerate() == 16000
        assert recording.getnframes() == seconds * 16000


def test_full_45_seconds_is_admitted_and_canonicalized():
    received = []
    call = bounded_whisper(lambda **payload: received.append(payload), PilotBudget(optimized=True))
    call(file=('misleading.mp4', silent_wav(45)), model='whisper-large-v3', duration=1)
    assert received[0]['file'][0] == 'pilot.wav'
    assert decode_recording(received[0]['file'][1])[1] == 45


@pytest.mark.parametrize('case', ['too_large', 'over_duration', 'corrupted', 'unsupported', 'false_header'])
def test_invalid_or_misleading_recording_never_reserves_whisper(case):
    if case == 'false_header':
        data = bytearray(silent_wav(46))
        # A misleading short WAV data chunk followed by undeclared samples.
        data[40:44] = (16000).to_bytes(4, 'little')
        data = bytes(data)
    else:
        data = {'too_large': lambda: b'0' * (MAX_UPLOAD_BYTES + 1), 'over_duration': lambda: silent_wav(45.125),
                'corrupted': lambda: silent_wav(1)[:-9], 'unsupported': lambda: b'ID3fixture'}[case]()
    budget = PilotBudget(optimized=True)
    call = bounded_whisper(lambda **_: pytest.fail('Invalid media reached the transport'), budget)
    with pytest.raises(BudgetExhausted):
        call(file=('fixture.webm', data, 'audio/webm'), model='whisper-large-v3', duration=1)
    assert budget.calls['transcription'] == 0
