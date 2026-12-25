from pathlib import Path
from zipfile import BadZipFile, ZipFile

from fastapi import HTTPException


ALLOWED_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
}


def validate_document(
    file_path: Path,
    original_filename: str,
) -> str:
    extension = Path(original_filename).suffix.lower()

    if extension not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail="Only PDF, DOCX, and TXT files are supported.",
        )

    if not file_path.is_file():
        raise HTTPException(400, "Invalid uploaded file.")

    if extension == ".pdf":
        with file_path.open("rb") as file:
            signature = file.read(8)

        if not signature.startswith(b"%PDF-"):
            raise HTTPException(400, "Invalid PDF file.")

    elif extension == ".docx":
        try:
            with ZipFile(file_path) as archive:
                names = set(archive.namelist())

                if (
                    "[Content_Types].xml" not in names
                    or "word/document.xml" not in names
                ):
                    raise HTTPException(
                        400,
                        "Invalid DOCX document.",
                    )

                if archive.testzip() is not None:
                    raise HTTPException(
                        400,
                        "DOCX archive is corrupted.",
                    )

        except BadZipFile:
            raise HTTPException(400, "Invalid DOCX file.")

    elif extension == ".txt":
        try:
            with file_path.open(
                "r",
                encoding="utf-8-sig",
            ) as file:
                for _ in file:
                    pass

        except UnicodeDecodeError:
            raise HTTPException(
                400,
                "TXT files must use UTF-8 encoding.",
            )

    return ALLOWED_TYPES[extension]
