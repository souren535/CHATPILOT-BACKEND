from io import BytesIO
from pathlib import Path

from fastapi import HTTPException
from google import genai
from google.genai import types
from pypdf import PdfReader, PdfWriter

from app.core.config import settings


MAX_OCR_PAGES = 40


def ocr_pdf(file_path: Path) -> list[dict]:
    """Extract text from a scanned PDF with Gemini, preserving page numbers."""
    reader = PdfReader(str(file_path))
    total_pages = len(reader.pages)

    if total_pages > MAX_OCR_PAGES:
        raise HTTPException(
            status_code=422,
            detail=f"Scanned PDFs are limited to {MAX_OCR_PAGES} pages.",
        )

    client = genai.Client(api_key=settings.GEMINI_API_KEY)
    pages = []

    for page_number, page in enumerate(reader.pages, start=1):
        writer = PdfWriter()
        writer.add_page(page)
        buffer = BytesIO()
        writer.write(buffer)

        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=[
                types.Part.from_bytes(
                    data=buffer.getvalue(),
                    mime_type="application/pdf",
                ),
                "Transcribe all readable text on this page in its original language. "
                "Return only the text.",
            ],
            config=types.GenerateContentConfig(
                temperature=0,
                max_output_tokens=settings.GEMINI_MAX_OUTPUT_TOKENS,
            ),
        )
        text = (response.text or "").strip()
        if text:
            pages.append({"text": text, "page_number": page_number})

    return pages
