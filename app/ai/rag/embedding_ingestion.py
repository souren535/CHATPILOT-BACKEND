from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.ai.rag.embeddings import embed_documents


BATCH_SIZE = 32
EMBEDDING_DIMENSIONS = 768


async def embed_document_chunks(
    db: AsyncSession,
    document_id: UUID,
    owner_id: UUID,
):
    result = await db.execute(
        select(Document)
        .where(
            Document.id == document_id,
            Document.owner_id == owner_id,
        )
        .with_for_update()
    )

    document = result.scalar_one_or_none()

    if document is None:
        raise HTTPException(404, "Document not found.")

    if document.status == "embedding":
        raise HTTPException(
            409,
            "Document embeddings are already being generated.",
        )

    if document.status not in (
        "processed",
        "embedding_failed",
        "embedded",
    ):
        raise HTTPException(
            409,
            "Document must be processed before embedding.",
        )

    result = await db.execute(
        select(DocumentChunk)
        .where(
            DocumentChunk.document_id == document_id,
            DocumentChunk.embedding.is_(None),
        )
        .order_by(DocumentChunk.chunk_index)
    )

    chunks = result.scalars().all()

    if not chunks:
        result = await db.execute(
            select(DocumentChunk.id)
            .where(
                DocumentChunk.document_id == document_id
            )
            .limit(1)
        )

        if result.scalar_one_or_none() is None:
            raise HTTPException(
                400,
                "Document has no chunks. Process it first.",
            )

        document.status = "embedded"
        await db.commit()

        return {
            "document_id": str(document_id),
            "status": "embedded",
            "new_embedded": 0,
            "message": "All chunks already have embeddings.",
        }

    document.status = "embedding"
    await db.commit()

    total_embedded = 0

    try:
        for start in range(0, len(chunks), BATCH_SIZE):
            batch = chunks[start:start + BATCH_SIZE]
            texts = [chunk.content for chunk in batch]

            vectors = await embed_documents(texts)

            if len(vectors) != len(texts):
                raise ValueError(
                    "Embedding count does not match chunk count."
                )

            for chunk, vector in zip(batch, vectors):
                if len(vector) != EMBEDDING_DIMENSIONS:
                    raise ValueError(
                        "Unexpected embedding dimension."
                    )

                chunk.embedding = vector

            await db.commit()
            total_embedded += len(batch)

        result = await db.execute(
            select(Document).where(
                Document.id == document_id,
                Document.owner_id == owner_id,
            )
        )

        document = result.scalar_one_or_none()

        if document is None:
            raise ValueError(
                "Document was removed during embedding."
            )

        document.status = "embedded"
        await db.commit()

        return {
            "document_id": str(document_id),
            "status": "embedded",
            "new_embedded": total_embedded,
        }

    except Exception:
        await db.rollback()

        result = await db.execute(
            select(Document).where(
                Document.id == document_id,
                Document.owner_id == owner_id,
            )
        )

        document = result.scalar_one_or_none()

        if document is not None:
            document.status = "embedding_failed"
            await db.commit()

        raise
