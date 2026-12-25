
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    description: str | None = None
    instructions: str | None = None
    
class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    description: str | None = None
    instructions: str | None = None

class ProjectResponse(BaseModel):
    id: UUID
    name: str
    description: str | None 
    instructions: str | None 
    created_at: datetime
    updated_at: datetime
    
    model_config = ConfigDict(from_attributes=True)    
    