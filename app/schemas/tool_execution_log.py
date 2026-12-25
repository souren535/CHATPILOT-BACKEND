from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class ToolExecutionLogResponse(BaseModel):
    id: UUID
    conversation_id: UUID | None
    approval_id: UUID | None
    mcp_server_id: UUID | None
    tool_name: str
    arguments: dict
    result_summary: str | None
    status: str
    error_message: str | None
    started_at: datetime
    completed_at: datetime | None

    model_config = {"from_attributes": True}
