from groq import Groq

# Initialize the model using Groq API for ultra-fast Whisper STT
groq_client = Groq(max_retries=0, timeout=25)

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
