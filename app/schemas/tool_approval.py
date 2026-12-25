from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

class ToolApprovalCreate(BaseModel):
    conversation_id: UUID | None = None
    mcp_server_id: UUID
    tool_name: str = Field(min_length=1, max_length=150)
    arguments: dict


class ToolApprovalRejectRequest(BaseModel):
    rejection_reason: str | None = Field(default=None, max_length=1000)


class ToolApprovalResponse(BaseModel):
    id: UUID
    conversation_id: UUID | None
    mcp_server_id: UUID
    tool_name: str
    arguments: dict
    status: str
    rejection_reason: str | None
    expires_at: datetime
    resolved_at: datetime | None
    created_at: datetime
    
    model_config = {"from_attributes": True}
    


class ToolApprovalReject(BaseModel):
    reason: str | None = Field(default=None, max_length=500)
