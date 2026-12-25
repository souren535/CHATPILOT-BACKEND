from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.mcp_server import MCPServer
from app.models.mcp_tool import MCPTool
from app.models.tool_approval import ToolApproval


async def get_mcp_server_overview(
    db: AsyncSession,
    owner_id: UUID,
    server_id: UUID,
):
    server_result = await db.execute(
        select(MCPServer).where(
            MCPServer.id == server_id,
            MCPServer.owner_id == owner_id,
        )
    )

    server = server_result.scalar_one_or_none()

    if server is None:
        raise HTTPException(404, "MCP server not found.")

    tool_result = await db.execute(
        select(
            func.count(MCPTool.id),
            func.count(MCPTool.id).filter(
                MCPTool.enabled.is_(True)
            ),
            func.count(MCPTool.id).filter(
                MCPTool.enabled.is_(False)
            ),
            func.count(MCPTool.id).filter(
                MCPTool.is_available.is_(False)
            ),
        ).where(
            MCPTool.mcp_server_id == server_id
        )
    )

    total, enabled, disabled, unavailable = (
        tool_result.one()
    )

    approval_result = await db.execute(
        select(func.count(ToolApproval.id)).where(
            ToolApproval.mcp_server_id == server_id,
            ToolApproval.owner_id == owner_id,
            ToolApproval.status == "pending",
        )
    )

    pending_approvals = approval_result.scalar_one()

    return {
        "id": server.id,
        "name": server.name,
        "transport": server.transport,
        "status": server.status,
        "total_tools": total,
        "enabled_tools": enabled,
        "disabled_tools": disabled,
        "unavailable_tools": unavailable,
        "pending_approvals": pending_approvals,
        "last_connected_at": server.last_connected_at,
        "last_error": server.last_error,
        "created_at": server.created_at,
    }