from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

class MessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=10000)
    role: Literal["user"] = "user"
    

class MessageResponse(BaseModel):
    id: UUID
    conversation_id: UUID
    content: str
    role: str
    metadata_json: dict | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)