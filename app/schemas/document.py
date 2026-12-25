
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

class DocumentResponse(BaseModel):
    id: uuid.UUID
    owner_id: uuid.UUID
    project_id: uuid.UUID | None
    conversation_id: uuid.UUID | None
    filename: str
    mime_type: str
    file_size: int
    status: str
    created_at: datetime
    
    model_config = ConfigDict(from_attributes=True)
    