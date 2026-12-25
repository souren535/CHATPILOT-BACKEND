from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.models.project import Project
from app.models.conversation import Conversation
from app.ai.rag.embeddings import embed_query

async def retrieve_relevant_chunks(
    db: AsyncSession,
    owner_id: UUID,
    query: str,
    project_id: UUID | None = None,
    conversation_id: UUID | None = None,
    top_k: int  = 5,
):
    
    SIMILARITY_DISTANCE_THRESHOLD = 0.65
    
    if not query.strip():
        raise HTTPException(400, "Search query cannot be empty.")
    
    if not 1 <= top_k <= 20:
        raise HTTPException(400, "top_k must be between 1 and 20. ")
    
    conversation_project_id = None
    
    if project_id is not None:
        result = await db.execute(
            select(
                Project.id
            ).where(
                Project.id == project_id,
                Project.owner_id == owner_id,
            )
        )
        
        if result.scalar_one_or_none() is None:
            raise HTTPException(404, "Project not found .")
    
    if conversation_id is not None:
        result = await db.execute(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.owner_id == owner_id,
            )
        )
        conversation = result.scalar_one_or_none()
        if conversation is None:
            raise HTTPException(404, "Conversation not found.")
        conversation_project_id = conversation.project_id

        if (
            project_id is not None
            and conversation_project_id != project_id
        ):
            raise HTTPException(
                400,
                "Conversation does not belong to this project.",
            )
    
    query_vector = await embed_query(query)
    
    distance = DocumentChunk.embedding.cosine_distance(
        query_vector
    ).label("distance")
    
    statement = (
        select(
            DocumentChunk,
            Document.id.label("source_document_id"),
            Document.filename.label("source_filename"),
            DocumentChunk.page_number.label("source_page"),
            distance,
        )
    )
    
    statement = statement.where(Document.owner_id == owner_id)

    if project_id is not None and conversation_id is not None:
        statement = statement.where(
            or_(
                Document.project_id == project_id,
                Document.conversation_id == conversation_id,
            )
        )

    elif project_id is not None:
        statement = statement.where(Document.project_id == project_id)

    elif conversation_id is not None:
        scope_conditions = [
            Document.conversation_id == conversation_id
        ]
        
        if conversation_project_id is not None:
            scope_conditions.append(
                Document.project_id == conversation_project_id
            )
        statement = statement.where(or_(*scope_conditions))
        
    else:
        statement = statement.where(
            Document.project_id.is_(None),
            Document.conversation_id.is_(None),
        )
    
    statement = (
        statement.order_by(
            distance.asc()
        ).limit(top_k)
    )
    
    result = await db.execute(
        statement
    )
    rows = result.all()
    
    rows = [
        row for row in rows
        if row.distance <= SIMILARITY_DISTANCE_THRESHOLD
    ]
    
    return [{
            "chunk_id": str(row.DocumentChunk.id),
            "document_id": str(row.source_document_id),
            "filename": row.source_filename,
            "content": row.DocumentChunk.content,
            "page_number": row.source_page,
            "chunk_index": row.DocumentChunk.chunk_index,
            "distance": float(row.distance),
    } for row in rows]
