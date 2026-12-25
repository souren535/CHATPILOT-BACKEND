from uuid import UUID

from typing import Literal

from pydantic import BaseModel, Field

class ResearchRequest(BaseModel):
    question: str = Field(min_length=2, max_length=5000)
    project_id: UUID | None = None
    conversation_id: UUID | None = None

    source_mode: Literal["documents", "web", "both"] = "documents"
    

class ResearchResponse(BaseModel):
    question: str
    source_mode: str
    answer: str
    citations: list[dict]