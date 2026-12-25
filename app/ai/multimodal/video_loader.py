from pathlib import Path
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.document import Document
from app.models.conversation import Conversation


ALLOWED_VIDEO_TYPES = {
    "video/mp4",
    "video/quicktime",
    "video/webm",
}

async def load_chat_videos(
    db: AsyncSession,
    owner_id: UUID,
    video_document_ids: list[UUID],
    conversation_id: UUID
) -> list[dict]:
    
    if not video_document_ids:
        return []
    
    result = await db.execute(
        select(Document).where(
            Document.id.in_(video_document_ids),
            Document.owner_id == owner_id,
            Document.mime_type.in_(ALLOWED_VIDEO_TYPES)
        )
    )
    
    documents = result.scalar().all()
    
    if len(documents) != len(set(video_document_ids)):
        raise HTTPException(
            status_code=404,
            detail="One or more videos were not found.",
        )
    
    conversation_result = await db.execute(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.owner_id == owner_id
        )
    )
    
    conversation = conversation_result.scalar_one_or_none()
    
    if conversation is None:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found.",
        )
    
    upload_dir = Path(settings.UPLOAD_DIR).resolve()
    videos = []
    
    for document in documents:
        valid_scope = (
            document.conversation_id == conversation_id
            or(
                document.project_id is not None
                and document.project_id == conversation.project_id
            )
        )
        
        if not valid_scope:
            raise HTTPException(
                status_code=403,
                detail="Video does not belong to this conversation.",
            )
        
        storage_path = (
            upload_dir / document.storage_key
        ).resolve()
        
        if storage_path.parent != upload_dir:
            raise HTTPException(
                status_code=400,
                detail="Invalid video storage path.",
            )
        
        if not storage_path.is_file():
            raise HTTPException(
                status_code=404,
                detail="Stored video file not found.",
            )
        
        videos.append({
            "document_id": document.id,
            "filename": document.filename,
            "mime_type": document.mime_type,
            "path": str(storage_path),
        })
    
    return videos
