import edge_tts
import os
from contextlib import suppress
from tempfile import NamedTemporaryFile

async def generate_audio(text: str, voice: str = "en-US-AriaNeural") -> str:
    """
    Generate audio from text using edge-tts.
    Returns the path to the generated audio file.
    """
    communicate = edge_tts.Communicate(text, voice)
    
    # Create a temporary file to hold the MP3 audio
    temp_file = NamedTemporaryFile(delete=False, suffix=".mp3")
    temp_file.close()
    
    try:
        await communicate.save(temp_file.name)
    except BaseException:
        with suppress(OSError):
            os.remove(temp_file.name)
        raise
    return temp_file.name
