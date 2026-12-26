from pathlib import Path
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.document import Document
from app.models.conversation import Conversation
async def load_chat_images(
    db:AsyncSession,
    owner_id: UUID,
    image_document_ids: list[UUID],
    conversation_id: UUID,
) -> list[dict]:
    if not image_document_ids:
        return []
    
    result = await db.execute(
        select(Document).where(
            Document.id.in_(image_document_ids),
            Document.owner_id == owner_id,
            Document.mime_type.in_([
                "image/jpeg",
                "image/png",
                "image/webp",
            ]),
        )
    )
    
    documents = result.scalars().all()
    
    if len(documents) != len(set(image_document_ids)):
        raise HTTPException(
            status_code=404,
            detail="One or more images were not found."
        )
    
    images = []

    conversation_result = await db.execute(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.owner_id == owner_id,
        )
    )
    conversation = conversation_result.scalar_one_or_none()

    if conversation is None:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found.",
        )
    
    upload_dir = Path(settings.UPLOAD_DIR).resolve()
    
    for document in documents:
        valid_scope = (
            document.conversation_id == conversation_id
            or (
                document.project_id is not None
                and document.project_id == conversation.project_id
            )
        )
        
        if not valid_scope:
            raise HTTPException(
                status_code=403,
                detail="Image does not belong to this conversation.",
            )
        storage_path = (upload_dir / document.storage_key).resolve()
        
        if storage_path.parent != upload_dir:
            raise HTTPException(
                status_code=400,
                detail="Invalid image storage path."
            )
            
        if not storage_path.is_file():
            raise HTTPException(
                status_code=404,
                detail="Stored image file not found.",
            )
        
        image_bytes = storage_path.read_bytes()
        
        images.append(
            {
            "document_id": document.id,
            "mime_type": document.mime_type,
            "bytes": image_bytes,
            "path": str(storage_path),
            "filename": document.filename,
            }
        )
    
    return images
