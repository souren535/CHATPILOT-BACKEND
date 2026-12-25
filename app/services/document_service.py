from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation
from app.models.document import Document
from app.models.project import Project

async def list_documents(
    db:AsyncSession,
    owner_id: UUID,
    project_id: UUID | None = None,
    conversation_id: UUID | None = None
):
    conversation = None
    if conversation_id is not None:
        conversation_result = await db.execute(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.owner_id == owner_id,
            )
        )
        conversation = conversation_result.scalar_one_or_none()
        if conversation is None:
            raise HTTPException(404, "Conversation not found.")

        if project_id is not None and conversation.project_id != project_id:
            raise HTTPException(
                400,
                "Conversation does not belong to this project.",
            )

    scope_project_id = project_id or (
        conversation.project_id if conversation is not None else None
    )
    if scope_project_id is not None:
        project_result = await db.execute(
            select(Project.id).where(
                Project.id == scope_project_id,
                Project.owner_id == owner_id,
            )
        )
        if project_result.scalar_one_or_none() is None:
            raise HTTPException(404, "Project not found.")

    query = select(Document).where(
        Document.owner_id == owner_id
    )

    if scope_project_id is not None and conversation_id is not None:
        query = query.where(
            or_(
                Document.project_id == scope_project_id,
                Document.conversation_id == conversation_id,
            )
        )
    elif scope_project_id is not None:
        query = query.where(
            Document.project_id == scope_project_id
        )
    elif conversation_id is not None:
        query = query.where(Document.conversation_id == conversation_id)
    
    result = await db.execute(
        query.order_by(Document.created_at.desc())
    )    
    return result.scalars().all()

async def get_document(db:AsyncSession, owner_id: UUID, document_id: UUID):
    result = await db.execute(
        select(Document).where(
            Document.id == document_id,
            Document.owner_id == owner_id
        )
    )
    document = result.scalar_one_or_none()
    
    if document is None:
        raise HTTPException(404, "Document not Found")
    
    return document
