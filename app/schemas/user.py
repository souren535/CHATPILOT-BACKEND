
from pydantic import BaseModel, EmailStr, ConfigDict
from uuid import UUID 
from datetime import datetime

class UserResponse(BaseModel):
    id: UUID
    email: EmailStr
    display_name: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

