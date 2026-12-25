from pydantic import BaseModel
from uuid import UUID

class ImageAnalysisResponse(BaseModel):
    document_id: UUID
    filename: str
    mime_type: str
    question: str
    answer: str
    

class VideoAnalysisResponse(BaseModel):
    document_id: UUID
    filename: str
    mime_type: str
    question: str
    answer: str