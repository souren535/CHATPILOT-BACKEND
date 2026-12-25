from uuid import UUID

from pydantic import BaseModel, Field


class MCPToolExecuteRequest(BaseModel):
    mcp_server_id: UUID
    tool_id: UUID
    arguments: dict = Field(default_factory=dict)
    conversation_id: UUID | None = None
