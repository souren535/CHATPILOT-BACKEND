from io import BytesIO
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

from fastapi import HTTPException
from google import genai
from google.genai import types
from pypdf import PdfReader, PdfWriter

from app.core.config import settings


MAX_OCR_PAGES = 40
PARALLEL_REQUESTS = 4


def ocr_pdf(file_path: Path) -> list[dict]:
    """Extract text from a scanned PDF with Gemini, preserving page numbers."""
    reader = PdfReader(str(file_path))
    total_pages = len(reader.pages)

    if total_pages > MAX_OCR_PAGES:
        raise HTTPException(
            status_code=422,
            detail=f"Scanned PDFs are limited to {MAX_OCR_PAGES} pages.",
        )

    # Serialize each page independently before issuing OCR requests. The pool
    # preserves input order when mapping results, so page numbers stay stable.
    page_files = []

    for page in reader.pages:
        writer = PdfWriter()
        writer.add_page(page)
        buffer = BytesIO()
        writer.write(buffer)
        page_files.append(buffer.getvalue())

    client = genai.Client(api_key=settings.GEMINI_API_KEY)

    def read_page(data: bytes) -> str:
        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=[
                types.Part.from_bytes(
                    data=data,
                    mime_type="application/pdf",
                ),
                "Transcribe all readable text on this page in its original language. "
                "Return only the text.",
            ],
            config=types.GenerateContentConfig(
                temperature=0,
                # OCR pages can be much denser than chat responses.
                max_output_tokens=max(settings.GEMINI_MAX_OUTPUT_TOKENS, 8192),
            ),
        )

        return (response.text or "").strip()

    with ThreadPoolExecutor(max_workers=PARALLEL_REQUESTS) as pool:
        texts = list(pool.map(read_page, page_files))

    pages = []
    for page_number, text in enumerate(texts, start=1):
        if text:
            pages.append({"text": text, "page_number": page_number})

    return pages
