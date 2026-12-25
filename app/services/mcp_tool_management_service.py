from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.mcp_server import MCPServer
from app.models.mcp_tool import MCPTool
from app.schemas.mcp_tool import MCPToolPermissionUpdate
from app.models.mcp_tool_permission_audit import MCPToolPermissionAudit

async def list_server_tools(
     db: AsyncSession,
    owner_id: UUID,
    server_id: UUID,
) -> list[MCPTool]:
    
    server_result = await db.execute(
        select(MCPServer.id).where(
            MCPServer.id == server_id,
            MCPServer.owner_id == owner_id,
        )
    )
    
    if server_result.scalar_one_or_none() is None:
        raise HTTPException(404, "MCP server not found.")
    result = await db.execute(
        select(MCPTool).where(MCPTool.mcp_server_id == server_id)
        .order_by(MCPTool.name.asc())
    )
    
    return list(result.scalars().all())

async def update_tool_permissions(
    db: AsyncSession,
    owner_id: UUID,
    server_id: UUID,
    tool_id: UUID,
    payload: MCPToolPermissionUpdate,
    changed_by: UUID,
) -> MCPTool:
    
    server_result = await db.execute(
        select(MCPServer.id).where(
            MCPServer.id == server_id,
            MCPServer.owner_id == owner_id,
        )
    )
    
    if server_result.scalar_one_or_none() is None:
         raise HTTPException(404, "MCP server not found.")
    
    result = await db.execute(
        select(MCPTool).where(
            MCPTool.id == tool_id,
            MCPTool.mcp_server_id == server_id,
        ).with_for_update()
    )
    
    tool = result.scalar_one_or_none()
    
    if tool is None:
        raise HTTPException(404, "MCP tool not found.")
    
    previous_values = {
        "enabled": tool.enabled,
        "risk_level": tool.risk_level,
        "requires_approval": tool.requires_approval,
    }
    if payload.enabled is not None:
        if payload.enabled and tool.risk_level == "unknown":
            raise HTTPException(
                status_code=400,
                detail="Review the tool's risk level before enabling it.",
            )
        tool.enabled = payload.enabled

    if payload.requires_approval is not None:
        if (
            payload.requires_approval is False
            and tool.risk_level != "read"
        ):
            raise HTTPException(
                status_code=403,
                detail="Approval cannot be disabled for this tool risk level.",
            )
        tool.requires_approval = payload.requires_approval

    if tool.risk_level in {"write", "destructive", "unknown"}:
        tool.requires_approval = True
    
    new_values = {
        "enabled": tool.enabled,
        "risk_level": tool.risk_level,
        "requires_approval": tool.requires_approval,
    }
    if previous_values != new_values:
        db.add(MCPToolPermissionAudit(
            tool_id=tool.id,
            changed_by=changed_by,
            action=(
                "enabled" if tool.enabled and not previous_values["enabled"]
                else "disabled" if previous_values["enabled"] and not tool.enabled
                else "updated"
            ),
            previous_values=previous_values,
            new_values=new_values,
        ))
    await db.commit()
    await db.refresh(tool)
    
    return tool


async def list_tool_permission_audits(
    db: AsyncSession,
    owner_id: UUID,
    server_id: UUID,
    tool_id: UUID,
) -> list[MCPToolPermissionAudit]:
    result = await db.execute(
        select(MCPToolPermissionAudit)
        .join(MCPTool, MCPTool.id == MCPToolPermissionAudit.tool_id)
        .join(MCPServer, MCPServer.id == MCPTool.mcp_server_id)
        .where(
            MCPToolPermissionAudit.tool_id == tool_id,
            MCPTool.mcp_server_id == server_id,
            MCPServer.owner_id == owner_id,
        )
        .order_by(MCPToolPermissionAudit.created_at.desc())
    )
    return list(result.scalars().all())
