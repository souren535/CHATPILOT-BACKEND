from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ToolExecutionResponse(BaseModel):
    id: UUID
    approval_id: UUID | None
    mcp_server_id: UUID | None
    tool_name: str
    status: str
    result_summary: str | None
    error_message: str | None
    started_at: datetime
    completed_at: datetime | None

    model_config = ConfigDict(from_attributes=True)