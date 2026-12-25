from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, HttpUrl, ConfigDict

class MCPServerCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    
    transport: Literal["streamable_http"] = "streamable_http"
    
    connection_config: dict = Field(default_factory=dict)
    credentials: dict = Field(default_factory=dict)

class MCPServerResponse(BaseModel):
    id: UUID
    name: str
    transport: str
    status: str
    last_connected_at: datetime | None = None
    last_error: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True,
    }

class MCPServerUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    url: HttpUrl | None = None
    credentials: dict[str, str] | None = None

    model_config = ConfigDict(extra="forbid")