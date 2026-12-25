from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, status, Response, HTTPException, UploadFile, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.models.project import Project
from app.models.conversation import Conversation
from app.models.document import Document
from app.schemas.document import DocumentResponse
from app.services.storage_service import (
    store_uploaded_file,
    remove_stored_file,
)
from app.services.document_validation import validate_document
from app.storage.local_storage import local_storage

from app.services.document_service import (
    list_documents,
    get_document
)

from app.ai.rag.ingestion import process_document
from app.ai.rag.embedding_ingestion import embed_document_chunks

router = APIRouter(prefix="/uploads", tags=["Documents"])

@router.post("/documents", response_model=DocumentResponse, status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    project_id: UUID | None = Form(None),
    conversation_id: UUID | None = Form(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if project_id and conversation_id:
        raise HTTPException(
            status_code=400,
            detail="Choose either a project or a conversation, not both.",
        )
    if not file.filename:
        raise HTTPException(400, "Filename is required.")
    
    if project_id:
        result = await db.execute(
            select(Project).where(Project.id == project_id, Project.owner_id == current_user.id)
        )
        
        if result.scalar_one_or_none() is None:
            raise HTTPException(404, "Project not found .")
    
    if conversation_id:
        result = await db.execute(
            select(
                Conversation
            ).where(
                Conversation.id == conversation_id,
                Conversation.owner_id == current_user.id
            )
        )    
        if result.scalar_one_or_none() is None:
            raise HTTPException(404, "Conversation not found .")
        
    storage_key = None
    committed = False
    
    try:
        storage_key, file_size = await store_uploaded_file(file)
        
        stored_path = local_storage.upload_dir / storage_key
        detected_mime_type = validate_document(
            stored_path,
            file.filename,
        )
        
        document = Document(
            owner_id = current_user.id,
            project_id = project_id,
            conversation_id = conversation_id,
            filename = Path(file.filename).name[:255],
            storage_key = storage_key,
            mime_type = detected_mime_type,
            file_size = file_size,
            status = "uploaded"
        )
        
        db.add(document)
        await db.commit()
        committed = True
        await db.refresh(document)
        
        return document
    
    except ValueError as exc:
        await db.rollback()
        if storage_key and not committed:
            remove_stored_file(storage_key)
        raise HTTPException(413, str(exc))
    
    except Exception:
        await db.rollback()
        if storage_key and not committed:
            remove_stored_file(storage_key)
        raise
    
    finally:
        await file.close()
        
@router.get("/documents", response_model=list[DocumentResponse])
async def get_documents(
  project_id: UUID | None = Query(None), 
  conversation_id: UUID | None = Query(None),
  db: AsyncSession = Depends(get_db),
  current_user: User = Depends(get_current_user) 
):
    
    if project_id is not None and conversation_id is not None:
        raise HTTPException(
            400,
            "Choose either a project or a conversation filter.",
        )
    
    return await list_documents(
        db=db,
        owner_id=current_user.id,
        project_id=project_id,
        conversation_id=conversation_id
    )

@router.get("/documents/{document_id}", response_model=DocumentResponse)

async def get_document_details(
    document_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    
    return await get_document(
        db=db,
        owner_id=current_user.id,
        document_id=document_id
    )

@router.delete("/documents/{document_id}", status_code=204)
async def delete_document(
    document_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    
    document = await get_document(
        db=db,
        owner_id=current_user.id,
        document_id=document_id,
    )
    
    storage_key = document.storage_key
    await db.delete(document)
    await db.commit()
    
    try:
        remove_stored_file(storage_key)
    
    except OSError:
        
        import logging
        logging.exception("Failed to delete stored document: %s", storage_key)
    
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/documents/{document_id}/process")
async def process_uploaded_document(
    document_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    
    return await process_document(
        db=db,
        document_id=document_id,
        owner_id=current_user.id
    )
    
@router.post("/documents/{document_id}/embed")
async def create_document_embeddings(
    document_id:UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await embed_document_chunks(
        db=db,
        document_id=document_id,
        owner_id=current_user.id,
    )
