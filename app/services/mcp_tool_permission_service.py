from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.mcp_server import MCPServer
from app.models.mcp_tool import MCPTool

async def update_mcp_tool_permissions(
    db: AsyncSession,
    owner_id: UUID,
    server_id: UUID,
    tool_id: UUID,
    enabled: bool | None = None,
    requires_approval: bool | None = None,
) -> MCPTool:
    result = await db.execute(
        select(MCPServer).where(
            MCPServer.id == server_id,
            MCPServer.owner_id == owner_id,
        )
    )
    server = result.scalar_one_or_none()
    if server is None:
        raise HTTPException(404,  "MCP server not found.")
    
    result = await db.execute(
        select(MCPTool).where(
            MCPTool.id == tool_id,
            MCPTool.mcp_server_id == server_id,
        )
    )
    tool  = result.scalar_one_or_none()
    if tool is None:
        raise HTTPException(
            404, "MCP tool not found."
        )
    
    if not tool.is_available:
        raise  HTTPException(
            409,
            "This tool is no longer available on the remote MCP server.",
        )
    
    if enabled is not None:
        if enabled and tool.risk_level == "unknown":
            raise HTTPException(
                status_code=400,
                detail="Review the tool's risk level before enabling it.",
            )
        tool.enabled = enabled
    
    if requires_approval is not None:
        if requires_approval is False and tool.risk_level != "read":
            raise HTTPException(
                status_code=403,
                detail="Approval cannot be disabled for this tool risk level.",
            )
        tool.requires_approval = requires_approval
    
    await db.commit()
    await db.refresh(tool)
    
    return tool
