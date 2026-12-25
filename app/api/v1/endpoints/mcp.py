from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.mcp_server import MCPServerCreate, MCPServerResponse
from app.services.mcp_server_service import (
    create_mcp_server,
    list_mcp_servers,
)
from uuid import UUID

from app.services.mcp_connection_service import (
    connect_mcp_server,
    disconnect_mcp_server,
    check_mcp_server_health,
)
from app.schemas.mcp_tool import MCPToolResponse
from app.services.mcp_tool_registry_service import sync_server_tools
from app.schemas.mcp_tool import (
    MCPToolPermissionUpdate,
    MCPToolPermissionAuditResponse,
    MCPToolResponse,
)

from app.services.mcp_tool_management_service import (
    list_server_tools,
    list_tool_permission_audits,
    update_tool_permissions,
)
from app.schemas.mcp_server import MCPServerUpdate
from app.services.mcp_server_service import update_mcp_server
from fastapi import Response, status
from app.services.mcp_server_service import delete_mcp_server
from app.services.mcp_connection_service import reconnect_mcp_server
router = APIRouter(prefix="/mcp/servers", tags=["MCP Servers"])


@router.post(
    "",
    response_model=MCPServerResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register_mcp_server(
    payload: MCPServerCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    
     return await create_mcp_server(
         db=db,
         owner_id=current_user.id,
         payload=payload
     )
    
@router.get(
    "",
    response_model=list[MCPServerResponse]
)

async def get_mcp_servers(db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    
    return await list_mcp_servers(
        db=db,
        owner_id=current_user.id
    )
    
@router.post("/{server_id}/connect")

async def connect_server(
    server_id: UUID,
    db: AsyncSession = Depends(get_db),
     current_user: User = Depends(get_current_user),
):
    
    return await connect_mcp_server(
        db=db,
        owner_id=current_user.id,
        server_id=server_id
    )
    
@router.post("/{server_id}/disconnect", response_model=MCPServerResponse)
async def disconnect_server(
    server_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await disconnect_mcp_server(
        db=db,
        owner_id=current_user.id,
        server_id=server_id,
    )

@router.post(
    "/{server_id}/sync-tools",
    response_model=list[MCPToolResponse],
)
async def sync_mcp_tools(
    server_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await sync_server_tools(
        db=db,
        owner_id=current_user.id,
        server_id=server_id,
    )
    
@router.get(
    "/{server_id}/tools",
    response_model=list[MCPToolResponse],
)
async def get_server_tools(
    server_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await list_server_tools(
        db=db,
        owner_id=current_user.id,
        server_id=server_id,
    )


@router.patch(
    "/{server_id}/tools/{tool_id}/permissions",
    response_model=MCPToolResponse,
)
async def update_server_tool_permissions(
    server_id: UUID,
    tool_id: UUID,
    payload: MCPToolPermissionUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await update_tool_permissions(
        db=db,
        owner_id=current_user.id,
        server_id=server_id,
        tool_id=tool_id,
        payload=payload,
        changed_by=current_user.id,
    )


@router.get(
    "/{server_id}/tools/{tool_id}/permission-audits",
    response_model=list[MCPToolPermissionAuditResponse],
)
async def get_server_tool_permission_audits(
    server_id: UUID,
    tool_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await list_tool_permission_audits(
        db=db,
        owner_id=current_user.id,
        server_id=server_id,
        tool_id=tool_id,
    )

@router.patch("/servers/{server_id}")
async def update_server(
  server_id: UUID,
  payload: MCPServerUpdate,
  db:AsyncSession = Depends(get_db),
  current_user: User = Depends(get_current_user)  
):
    
    server =  await update_mcp_server(
        db=db,
        owner_id=current_user.id,
        server_id=server_id,
        payload=payload,
    )
    
    return {
        "id": str(server.id),
        "name": server.name,
        "transport": server.transport,
        "status": server.status,
        "connection_config": {
            "url": server.connection_config.get("url")
        },
    }
    

@router.delete(
    "/servers/{server_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_server(
    server_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await delete_mcp_server(
        db=db,
        owner_id=current_user.id,
        server_id=server_id,
    )

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/servers/{server_id}/reconnect")
async def reconnect_server(
    server_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await reconnect_mcp_server(
        db=db,
        owner_id=current_user.id,
        server_id=server_id,
    )


@router.get("/servers/{server_id}/health")
async def get_server_health(
    server_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await check_mcp_server_health(
        db=db,
        owner_id=current_user.id,
        server_id=server_id,
    )
