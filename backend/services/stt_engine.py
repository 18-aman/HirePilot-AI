import os
import httpx
from groq import Groq

# Initialize the model using Groq API for ultra-fast Whisper STT
groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"), http_client=httpx.Client(verify=False))

def transcribe_audio(audio_path: str) -> str:
    """
    Transcribe the given audio file using Groq's whisper-large-v3.
    """
    with open(audio_path, "rb") as file:
        transcription = groq_client.audio.transcriptions.create(
          file=(audio_path, file.read()),
          model="whisper-large-v3",
          response_format="text",
        )
    return transcription.strip()
