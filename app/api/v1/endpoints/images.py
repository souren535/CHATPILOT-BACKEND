from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.multimodal.image_service import analyze_image
from app.ai.multimodal.image_validation import validate_image
from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.multimodal import ImageAnalysisResponse
from app.schemas.document import DocumentResponse
from app.services.image_service import create_image_document, verify_image_scope

router = APIRouter(prefix="/uploads/images", tags=["Image Analysis"])


@router.post("/analyze", response_model=ImageAnalysisResponse)
async def analyze_uploaded_image(
    file: UploadFile = File(...),
    question: str = Form(default="Describe this image in detail."),
    project_id: UUID | None = Form(default=None),
    conversation_id: UUID | None = Form(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    image_bytes = await validate_image(file)
    filename = file.filename or "uploaded-image"
    mime_type = file.content_type

    try:
        await verify_image_scope(db, current_user, project_id, conversation_id)

        answer = await analyze_image(
            image_bytes=image_bytes,
            mime_type=mime_type,
            question=question,
        )

        document = await create_image_document(
            db=db,
            current_user=current_user,
            file=file,
            project_id=project_id,
            conversation_id=conversation_id,
        )

        return ImageAnalysisResponse(
            document_id=document.id,
            filename=filename,
            mime_type=mime_type,
            question=question,
            answer=answer,
        )
    finally:
        await file.close()

@router.post("", response_model=DocumentResponse, status_code=201)
async def upload_image(
    file: UploadFile = File(...),
    project_id: UUID | None = Form(default=None),
    conversation_id: UUID | None = Form(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        await validate_image(file)
        return await create_image_document(
            db=db,
            current_user=current_user,
            file=file,
            project_id=project_id,
            conversation_id=conversation_id,
        )
    finally:
        await file.close()
