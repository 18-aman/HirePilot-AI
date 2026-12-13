"""Decode pilot recordings locally and send only the measured PCM samples."""

from io import BytesIO
from pathlib import Path
import subprocess
import wave

from dev.phase8f import BudgetExhausted, VOICE_LIMIT_SECONDS


MAX_UPLOAD_BYTES = 16 * 1024 * 1024
SAMPLE_RATE = 16_000


class AudioRejected(BudgetExhausted):
    pass


def decoder_path():
    # The pinned wheel ships a local binary. Do not download a decoder at runtime.
    import imageio_ffmpeg

    return Path(imageio_ffmpeg.__file__).parent / 'binaries' / _bundled_name()


def _bundled_name():
    from imageio_ffmpeg._utils import FNAME_PER_PLATFORM, get_platform

    return FNAME_PER_PLATFORM[get_platform()]


def _valid_wav_chunks(data):
    if int.from_bytes(data[4:8], 'little') + 8 != len(data):
        return False
    cursor = 12
    seen = set()
    while cursor + 8 <= len(data):
        marker = data[cursor:cursor + 4]
        size = int.from_bytes(data[cursor + 4:cursor + 8], 'little')
        if marker not in (b'fmt ', b'data', b'LIST', b'fact', b'JUNK', b'bext') or marker in seen:
            return False
        seen.add(marker)
        cursor += 8 + size + size % 2
    return cursor == len(data) and {b'fmt ', b'data'} <= seen


def decode_recording(data):
    if type(data) is not bytes or not 0 < len(data) <= MAX_UPLOAD_BYTES:
        raise AudioRejected("Pilot recording file size is outside the allowed range.")
    if data.startswith(b'\x1a\x45\xdf\xa3'):
        container = 'matroska'
    elif data.startswith(b'OggS'):
        container = 'ogg'
    elif data[4:8] == b'ftyp':
        container = 'mov'
    elif data.startswith(b'RIFF') and data[8:12] == b'WAVE':
        container = 'wav'
        if not _valid_wav_chunks(data):
            raise AudioRejected("Malformed pilot WAV recording.")
    else:
        raise AudioRejected("Unsupported pilot recording format.")

    try:
        result = subprocess.run([
            str(decoder_path()), '-nostdin', '-hide_banner', '-loglevel', 'error',
            '-xerror', '-err_detect', 'explode', '-protocol_whitelist', 'pipe',
            '-threads', '1', '-f', container, '-i', 'pipe:0', '-map', '0:a:0',
            '-t', str(VOICE_LIMIT_SECONDS + 1), '-af', 'asetpts=N/SR/TB',
            '-ac', '1', '-ar', str(SAMPLE_RATE), '-c:a', 'pcm_s16le', '-f', 's16le', 'pipe:1',
        ], input=data, capture_output=True, timeout=12, check=True)
    except (ImportError, KeyError, OSError, subprocess.SubprocessError):
        raise AudioRejected("Pilot recording could not be decoded locally.") from None
    pcm = result.stdout
    if result.stderr or len(pcm) % 2 or not 0 < len(pcm) <= 2 * SAMPLE_RATE * VOICE_LIMIT_SECONDS:
        raise AudioRejected("Malformed pilot recording or decoded duration exceeds 45 seconds.")
    target = BytesIO()
    with wave.open(target, 'wb') as output:
        output.setparams((1, 2, SAMPLE_RATE, 0, 'NONE', 'not compressed'))
        output.writeframes(pcm)
    return target.getvalue(), len(pcm) / (2 * SAMPLE_RATE)
