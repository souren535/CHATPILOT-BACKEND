
from uuid import UUID

from pydantic import BaseModel, Field


class DocumentSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=5000)
    project_id: UUID | None = None
    conversation_id: UUID | None = None
    top_k: int = Field(default=5, ge=1, le=20)


class RetrievedChunk(BaseModel):
    chunk_id: UUID
    document_id: UUID
    filename: str
    content: str
    page_number: int | None
    chunk_index: int
    distance: float


class DocumentSearchResponse(BaseModel):
    query: str
    total_results: int
    results: list[RetrievedChunk]
