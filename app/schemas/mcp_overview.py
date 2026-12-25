from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class MCPServerOverview(BaseModel):
    id: UUID
    name: str
    transport: str
    status: str

    total_tools: int
    enabled_tools: int
    disabled_tools: int
    unavailable_tools: int

    pending_approvals: int

    last_connected_at: datetime | None
    last_error: str | None

    created_at: datetime

    model_config = {"from_attributes": True}