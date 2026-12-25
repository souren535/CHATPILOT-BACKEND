from pathlib import Path
from uuid import UUID

from fastapi import HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation
from app.models.document import Document
from app.models.project import Project
from app.models.user import User
from app.services.storage_service import remove_stored_file, store_uploaded_file


async def verify_image_scope(
    db: AsyncSession,
    current_user: User,
    project_id: UUID | None = None,
    conversation_id: UUID | None = None,
) -> None:
    if project_id is not None and conversation_id is not None:
        raise HTTPException(
            status_code=400,
            detail="Choose either a project or a conversation, not both.",
        )

    if project_id is not None:
        result = await db.execute(
            select(Project).where(
                Project.id == project_id,
                Project.owner_id == current_user.id,
            )
        )
        if result.scalar_one_or_none() is None:
            raise HTTPException(status_code=404, detail="Project not found.")

    if conversation_id is not None:
        result = await db.execute(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.owner_id == current_user.id,
            )
        )
        if result.scalar_one_or_none() is None:
            raise HTTPException(status_code=404, detail="Conversation not found.")


async def create_image_document(
    db: AsyncSession,
    current_user: User,
    file: UploadFile,
    project_id: UUID | None = None,
    conversation_id: UUID | None = None,
) -> Document:
    await verify_image_scope(db, current_user, project_id, conversation_id)

    storage_key = None
    committed = False
    try:
        storage_key, file_size = await store_uploaded_file(file)
        document = Document(
            owner_id=current_user.id,
            project_id=project_id,
            conversation_id=conversation_id,
            filename=Path(file.filename or "uploaded-image").name[:255],
            storage_key=storage_key,
            mime_type=file.content_type,
            file_size=file_size,
            status="uploaded",
        )
        db.add(document)
        await db.commit()
        committed = True
        await db.refresh(document)
        return document
    except Exception:
        await db.rollback()
        if storage_key is not None and not committed:
            remove_stored_file(storage_key)
        raise
