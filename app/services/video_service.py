
import logging

from fastapi import HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.document import Document
from app.models.project import Project
from app.models.conversation import Conversation
from app.models.user import User

from app.services.storage_service import (
    store_uploaded_file,
    remove_stored_file,
)


logger = logging.getLogger(__name__)


async def create_video_document(
    db: AsyncSession,
    current_user: User,
    file: UploadFile,
    project_id=None,
    conversation_id=None,
):
    if project_id is not None and conversation_id is not None:
        raise HTTPException(
            status_code=400,
            detail="Choose either a project or a conversation.",
        )

    if project_id is not None:
        result = await db.execute(
            select(Project).where(
                Project.id == project_id,
                Project.owner_id == current_user.id,
            )
        )

        if result.scalar_one_or_none() is None:
            raise HTTPException(
                status_code=404,
                detail="Project not found.",
            )

    if conversation_id is not None:
        result = await db.execute(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.owner_id == current_user.id,
            )
        )

        if result.scalar_one_or_none() is None:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found.",
            )

    storage_key = None
    committed = False

    try:
        storage_key, file_size = await store_uploaded_file(
            file,
            max_size_mb=settings.MAX_VIDEO_UPLOAD_SIZE_MB,
        )

        document = Document(
            owner_id=current_user.id,
            project_id=project_id,
            conversation_id=conversation_id,
            filename=file.filename or "uploaded-video",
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

        logger.exception("Video upload or document insertion failed")

        if storage_key and not committed:
            remove_stored_file(storage_key)
        raise
