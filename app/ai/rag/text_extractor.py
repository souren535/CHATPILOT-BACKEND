from pathlib import Path

from docx import Document as WordDocument
from pypdf import PdfReader

def extract_pdf(file_path: Path) -> list[dict]:
    reader = PdfReader(str(file_path))
    
    pages = []
    
    for page_number, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        
        if text.strip():
            pages.append({
                "text": text,
                "page_number": page_number,
            })
    
    return pages

def extraact_docx(file_path: Path) -> list[dict]:
         doc = WordDocument(str(file_path))
         
         paragraphs = [
             paragraph.text.strip()
             for paragraph in doc.paragraphs
             if paragraph.text.strip()
         ]
         text = "\n\n".join(paragraphs)
         
         return [
             {
                 "text": text,
                 "page_number": None,
             }
         ] if text else []
         
def extract_text(file_path: Path) -> list[dict]:
    text = file_path.read_text(encoding="utf-8-sig")
    
    return [{
        "text": text,
        "page_number": None,
    }] if text.strip() else []
    
def extract_document_text(
    file_path: Path,
    mime_type: str
) -> list[dict]:
    if mime_type == "application/pdf":
        return extract_pdf(file_path)
    
    if mime_type == (
         "application/vnd.openxmlformats-officedocument."
         "wordprocessingml.document"
    ):
        return extraact_docx(file_path)
    
    if mime_type == "text/plain":
        return extract_text(file_path)
    
    raise ValueError("Unsupported document format .")

