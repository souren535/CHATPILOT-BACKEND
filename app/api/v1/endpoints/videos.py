from pathlib import Path
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    UploadFile,
    HTTPException,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.database.session import get_db
from app.core.config import settings
from app.models.user import User

from app.ai.multimodal.video_validation import validate_video
from app.ai.multimodal.video_service import analyze_video
from app.services.video_service import create_video_document
from app.schemas.multimodal import VideoAnalysisResponse


router = APIRouter()


@router.post(
    "/analyze",
    response_model=VideoAnalysisResponse,
)

async def analyze_uploaded_video(  file: UploadFile = File(...),
    question: str = Form(
        default="Summarize this video."
    ),
    project_id: UUID | None = Form(default=None),
    conversation_id: UUID | None = Form(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    ):
    
        video_bytes = await validate_video(file)
        filename = file.filename or "uploaded-video"
        mime_type = file.content_type
        
        document = await create_video_document(
            db=db,
            current_user=current_user,
            file=file,
            project_id=project_id,
            conversation_id=conversation_id,
        )
        
        video_path = (
        Path(settings.UPLOAD_DIR) / document.storage_key
    ).resolve()
        
        try:
            answer = await analyze_video(
                video_path=str(video_path),
                mime_type=mime_type,
                question=question,
            )
            
            document.status = "processed"
            await db.commit()
            
            return VideoAnalysisResponse(
                document_id=document.id,
                filename=filename,
                mime_type=mime_type,
                question=question,
                answer=answer,
            )
        except Exception:
            document.status = "failed"
            await db.commit()
            
            raise HTTPException(
                status_code=500,
                detail="Video analysis failed.",
            )
        
