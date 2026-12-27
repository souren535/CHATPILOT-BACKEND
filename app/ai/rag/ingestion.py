from pathlib import Path
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.config import settings
from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.ai.rag.text_extractor import extract_document_text
from app.ai.rag.chunker import chunk_pages
from app.ai.rag.ocr import ocr_pdf

async def process_document(
    db: AsyncSession, 
    document_id: UUID,
    owner_id: UUID,
):
    claim_result = await db.execute(
        update(Document)
        .where(
            Document.id == document_id,
            Document.owner_id == owner_id,
            Document.status.notin_(["processing", "embedding"]),
        )
        .values(status="processing")
        .returning(Document.id)
    )

    claimed_document_id = claim_result.scalar_one_or_none()

    if claimed_document_id is None:
        existing_result = await db.execute(
            select(Document).where(
                Document.id == document_id,
                Document.owner_id == owner_id,
            )
        )

        document = existing_result.scalar_one_or_none()

        if document is None:
            raise HTTPException(status_code=404, detail="Document not found")

        raise HTTPException(
            status_code=409,
            detail=(
                "Document cannot be processed while its status is "
                f"'{document.status}'."
            ),
        )

    await db.commit()

    result = await db.execute(
        select(Document).where(
            Document.id == document_id,
            Document.owner_id == owner_id,
        )
    )
    document = result.scalar_one_or_none()

    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")

    upload_dir = Path(settings.UPLOAD_DIR).resolve()
    file_path = (upload_dir / document.storage_key).resolve()

    try:
        if file_path.parent != upload_dir or not file_path.is_file():
            raise HTTPException(404, "Stored document file not found .")

        # Extract text without blocking the async event loop
        pages = await run_in_threadpool(
            extract_document_text,
            file_path,
            document.mime_type
        )

        if not pages and document.mime_type == "application/pdf":
            pages = await run_in_threadpool(ocr_pdf, file_path)
        
        if not pages:
            raise HTTPException(
        422,
        "No readable text found. This PDF may be a scan. Try a PDF with selectable text.",
    )
        
        chunks = await run_in_threadpool(chunk_pages, pages)
        
        if not chunks:
            raise HTTPException(422, "Could not split this document into searchable text.")
        
        await db.execute(
            delete(DocumentChunk).where(
                DocumentChunk.document_id == document_id
            )
        )
        
        for index, chunk in enumerate(chunks):
            db.add(
                DocumentChunk(
                    document_id = document.id,
                    chunk_index = index,
                    content = chunk['content'],
                    page_number=chunk["page_number"],
                    metadata_json = {
                        "start_index": chunk["start_index"],
                        "filename": document.filename
                    },
                )
            )
        
        document.status = "processed"
        await db.commit()
        
        return {
            "document_id": str(document.id),
            "status": document.status,
            "total_chunks": len(chunks)
        }
    
    except Exception:
        await db.rollback()
        
        result = await db.execute(
            select(
                Document
            ).where(
                Document.id == document_id,
                Document.owner_id == owner_id,
            )
        )
        
        document = result.scalar_one_or_none()
        
        if document is not None:
            document.status = "failed"
            await db.commit()
        
        raise
