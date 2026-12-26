from urllib.parse import urlsplit
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.mcp_server import MCPServer
from app.schemas.mcp_server import MCPServerCreate
from app.mcp.credentials import encrypt_credential
from app.schemas.mcp_server import MCPServerUpdate
from app.mcp.security import validate_mcp_url
from app.models.tool_approval import ToolApproval

def validate_mcp_config(connection_conofig: dict) -> str:
    """ Validate the initial Streamable HTTP connection configuration. """
    
    url = connection_conofig.get("url")
    if not isinstance(url, str) or not url:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A server URL is required.",
        )
    
    parsed = urlsplit(url)
    
    if(
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.fragment
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Provide a valid HTTPS MCP server URL.",
        )
        
    if set(connection_conofig.keys()) != {'url'}:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Only the 'url' connection setting is supported.",
        )
    
    return url

async def create_mcp_server(db: AsyncSession, owner_id: UUID, payload: MCPServerCreate) -> MCPServer:
    validate_mcp_config(payload.connection_config)
    
    encrypted_credentials = None
    if payload.credentials:
        encrypted_credentials = encrypt_credential(
            {"headers": payload.credentials}
        )
    
    server = MCPServer(
        owner_id=owner_id,
        name=payload.name.strip(),
        transport = payload.transport,
        connection_config=payload.connection_config,
        encrypted_credentials=encrypted_credentials,
        status="disconnected",
    )
    db.add(server)
    await db.commit()
    await db.refresh(server)
    
    return server


async def list_mcp_servers(db: AsyncSession, owner_id: UUID, ) -> list[MCPServer]:
    result = await db.execute(
        select(MCPServer).where(
            MCPServer.owner_id == owner_id
        ).order_by(MCPServer.created_at.desc())
    )
    
    return list(result.scalars().all())


async def update_mcp_server(
    db: AsyncSession,
    owner_id: UUID,
    server_id: UUID,
    payload: MCPServerUpdate
) -> MCPServer:
    result = await db.execute(
        select(MCPServer).where(
            MCPServer.id == server_id,
            MCPServer.owner_id == owner_id,
        )
    )
    
    server = result.scalar_one_or_none()
    
    if server is None:
         raise HTTPException(
            status_code=404,
            detail="MCP server not found.",
        )
        
    changes = payload.model_dump(exclude_unset=True)
    
    if "name" in changes and changes["name"] is not None:
        server.name = changes["name"]
    config = dict(server.connection_config or {})
    
    if "url" in changes and changes["url"] is not None:
        new_url = str(changes["url"])
        
        validate_mcp_url(new_url)
        
        config["url"] = new_url
        server.connection_config = config
    if "credentials" in changes:
        credentials = changes["credentials"]
        
        if credentials is not None:
            server.encrypted_credentials = encrypt_credential(
                {"headers": credentials}
            )
    
    if any(key in changes for key in ("url", "credentials")):
        server.status = "disconnected"
        server.last_error = None
    
    await db.commit()
    await db.refresh(server)
    
    return server


async def delete_mcp_server(
    db: AsyncSession,
    owner_id: UUID,
    server_id:UUID
) -> None:
    
    result = await db.execute(
        select(MCPServer)
        .where(
            
            MCPServer.id == server_id,
            MCPServer.owner_id ==  owner_id
               
        ).with_for_update()
    )
    server = result.scalar_one_or_none()
    if server is None:
         raise HTTPException(
            status_code=404,
            detail="MCP server not found.",
        )
    
    await db.execute(
        update(ToolApproval).where(
            ToolApproval.mcp_server_id == server_id,
            ToolApproval.owner_id == owner_id,
            ToolApproval.status == "pending",
        ).values(
            status="cancelled",
        )
    )
    
    await db.delete(server)
    await db.commit()
