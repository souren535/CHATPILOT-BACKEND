from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.mcp_tool import MCPTool


VALID_RISK_LEVELS = {
    "read",
    "write",
    "destructive",
    "unknown",
}

async def get_tool_permission(
    db: AsyncSession,
    server_id: UUID,
    tool_name: str,
    *,
    lock: bool = False,
) -> MCPTool:
    query = select(MCPTool).where(
            MCPTool.mcp_server_id == server_id,
            MCPTool.name == tool_name,
        )
    if lock:
        query = query.with_for_update()
    result = await db.execute(query)
    
    tool = result.scalar_one_or_none()
    
    if tool is None:
         raise HTTPException(
            status_code=403,
            detail="Tool is not registered.",
        )

    if not tool.is_available:
        raise HTTPException(
            status_code=403,
            detail="This MCP tool is unavailable.",
        )
    
    if not tool.enabled:
          raise HTTPException(
            status_code=403,
            detail="This MCP tool is disabled.",
        )
    
    if tool.risk_level not in VALID_RISK_LEVELS:
         raise HTTPException(
            status_code=403,
            detail="Invalid MCP tool risk classification.",
        )
    
    requires_approval = (
        tool.requires_approval
        or tool.risk_level in {"write", "destructive", "unknown"}
    )
    
    return tool
