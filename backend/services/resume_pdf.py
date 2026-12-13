"""Bounded PDF intake for candidate-uploaded resumes."""
from io import BytesIO

from fastapi import HTTPException
from PyPDF2 import PdfReader
from backend.timing import timed

MAX_PDF_BYTES = 5 * 1024 * 1024
MAX_PAGES = 30
MAX_RESUME_CHARACTERS = 100_000


@timed("resume_parsing")
def extract_resume(file):
    data = file.read(MAX_PDF_BYTES + 1)
    if len(data) > MAX_PDF_BYTES:
        raise HTTPException(413, "Upload a PDF resume of 5 MB or less.")
    if not data.startswith(b"%PDF-"):
        raise HTTPException(415, "Upload a PDF document, exported as a PDF.")
    try:
        reader = PdfReader(BytesIO(data), strict=True)
        if reader.is_encrypted:
            raise HTTPException(422, "Remove the PDF password protection and upload it again.")
        if len(reader.pages) > MAX_PAGES:
            raise HTTPException(422, "Upload a resume with no more than 30 pages.")
        parts, length = [], 0
        for page in reader.pages:
            item = (page.extract_text() or "").strip()
            length += len(item)
            if length > MAX_RESUME_CHARACTERS:
                raise HTTPException(422, "The PDF contains too much text. Upload a shorter resume.")
            if item:
                parts.append(item)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(422, "This PDF could not be read. Export a fresh PDF and try again.") from None
    if not parts:
        raise HTTPException(422, "No selectable text was found. Export a text-based PDF and try again.")
    return "\n".join(parts)
