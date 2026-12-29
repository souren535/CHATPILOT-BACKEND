from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

class ChatRequest(BaseModel):
    content: str = Field(min_length=1, max_length=50000)
    conversation_id: UUID | None = None
    project_id: UUID | None = None
    edit_message_id: UUID | None = None
    image_document_ids: list[UUID] = Field(
        default_factory=list,
        max_length=5,
    )
    video_document_ids: list[UUID] = Field(
        default_factory=list,
        max_length=2,
    )
    enable_mcp: bool = False
    enable_web_search: bool = False
    
    
class ChatCitation(BaseModel):
    source_label: str
    document_id: UUID
    filename: str
    page_number: int | None = None
    chunk_index: int
    chunk_id: UUID

class ChatResponse(BaseModel):
    conversation_id: UUID
    conversation_title: str | None = None
    message_id: UUID
    role: str
    content: str
    created_at: datetime
    citations: list[ChatCitation] = Field(default_factory=list)
    

