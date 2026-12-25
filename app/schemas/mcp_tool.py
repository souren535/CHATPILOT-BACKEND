from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, model_validator

class MCPToolPermissionUpdate(BaseModel):
    enabled: bool | None = None
    requires_approval: bool | None = None
    @model_validator(mode="after")
    def validate_update(self):
        if self.enabled is None and self.requires_approval is None:
            raise ValueError("At least one permission setting must be provided.")
        return self 

class MCPToolUpdate(BaseModel):
    enabled: bool | None = None
    requires_approval: bool | None = None
    
class MCPToolResponse(BaseModel):
    id: UUID
    mcp_server_id: UUID
    name: str
    description: str | None
    input_schema: dict
    risk_level: str
    enabled: bool
    requires_approval: bool
    is_available: bool
    discovered_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MCPToolPermissionAuditResponse(BaseModel):
    id: UUID
    tool_id: UUID
    changed_by: UUID
    action: str
    previous_values: dict
    new_values: dict
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)



class MCPToolListResponse(BaseModel):
    server_id: UUID
    total: int
    tools: list[MCPToolResponse]
    
class MCPToolEnableUpdate(BaseModel):
    enabled: bool
