
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.models.mcp_server import MCPServer
from app.models.mcp_tool import MCPTool
from app.schemas.mcp_tool import MCPToolListResponse, MCPToolResponse, MCPToolEnableUpdate
from app.services.mcp_tool_service import (
    sync_mcp_tools,
    list_mcp_tools as get_mcp_tool_list,
)
from app.schemas.mcp_tool import MCPToolPermissionUpdate
from app.services.mcp_tool_permission_service import (
    update_mcp_tool_permissions,
)

router = APIRouter(
    prefix="/mcp/servers",
    tags=["MCP Tools"],
)


@router.get(
    "/{server_id}/tools",
    response_model=MCPToolListResponse,
)
async def list_mcp_tools(
    server_id: UUID,
    available_only: bool = True,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
     return await get_mcp_tool_list(
         db,
         server_id,
         available_only,
         owner_id=current_user.id
     )


@router.post(
    "/{server_id}/tools/refresh",
    response_model=MCPToolListResponse,
)
async def refresh_mcp_tools(
    server_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    tools = await sync_mcp_tools(
        db=db,
        owner_id=current_user.id,
        server_id=server_id,
    )

    available_tools = [
        tool for tool in tools if tool.is_available
    ]

    return MCPToolListResponse(
        server_id=server_id,
        total=len(available_tools),
        tools=available_tools,
    )

@router.patch(
    "/{server_id}/tools/{tool_id}",
    response_model=MCPToolResponse,
)
async def update_tool_permissions(
    server_id: UUID,
    tool_id: UUID,
    payload: MCPToolPermissionUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await update_mcp_tool_permissions(
        db,
        owner_id=current_user.id,
        server_id=server_id,
        tool_id=tool_id,
        enabled=payload.enabled,
        requires_approval=payload.requires_approval
    )

@router.patch(
    "/{server_id}/tools/{tool_id}/enable",
    response_model=MCPToolResponse,
)
async def enable_or_disable_tool(
    server_id: UUID,
    tool_id: UUID,
    payload: MCPToolEnableUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await update_mcp_tool_permissions(
        db=db,
        owner_id=current_user.id,
        server_id=server_id,
        tool_id=tool_id,
        enabled=payload.enabled
    )
