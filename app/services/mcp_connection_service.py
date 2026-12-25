from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.mcp_server import MCPServer
from app.services.mcp_tool_service import sync_mcp_tools
from app.mcp.client import discover_server_tools
from app.services.tool_execution_log_service import sanitize_error_message

BASE_RETRY_SECONDS = 30
MAX_RETRY_SECONDS = 3600


def _schedule_next_retry_if_due(server: MCPServer, now: datetime) -> None:
    if server.next_retry_at is not None and server.next_retry_at > now:
        return

    delay_seconds = min(
        BASE_RETRY_SECONDS * (2 ** max(server.retry_count, 0)),
        MAX_RETRY_SECONDS,
    )
    server.next_retry_at = now + timedelta(seconds=delay_seconds)


async def get_owned_mcp_server(
    db: AsyncSession,
    owner_id: UUID,
    server_id: UUID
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
            status_code=status.HTTP_404_NOT_FOUND,
            detail="MCP server not found.",
        )
    
    return server

async def connect_mcp_server(
    db: AsyncSession, 
    owner_id: UUID, 
    server_id: UUID
) -> dict:
    result = await db.execute(
        select(
            MCPServer
        ).where(
            MCPServer.id == server_id,
            MCPServer.owner_id == owner_id,
        ).with_for_update()
    )    
    server = result.scalar_one_or_none()
    
    if server is None:
        raise HTTPException(
            status_code=404,
            detail="MCP server not found.",
        )

    if server.status == "connecting":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="MCP server connection is already in progress.",
        )
    if server.status == "disabled":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This MCP server is disabled.",
        )

    server.status = "connecting"
    await db.commit()

    try:
        
        tools = await sync_mcp_tools(
            db, 
            owner_id,
            server_id
        )
        server.status = "connected"
        server.retry_count = 0
        server.next_retry_at = None
        server.last_error = None
        server.last_connected_at = datetime.now(timezone.utc)
        server.last_checked_at = server.last_connected_at
        
        await db.commit()
        await db.refresh(server)
        
        return {    
            "server_id": str(server.id),
            "name": server.name,
            "status": server.status,
            "discovered_tools": len([
                   tool for tool in tools if tool.is_available
                ]),
        }
        
    except Exception as exc:
        await db.rollback()
        result = await db.execute(
            select(MCPServer).where(
                MCPServer.id == server_id,
                MCPServer.owner_id == owner_id,
            )
        )
        
        server = result.scalar_one_or_none()
        if server is not None:
            now = datetime.now(timezone.utc)
            server.status = "error"
            server.last_error = sanitize_error_message(str(exc))
            server.last_checked_at = now
            _schedule_next_retry_if_due(server, now)
            await db.commit()
        
        if isinstance(exc, HTTPException):
            raise exc    
        
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not connect to the MCP server or discover its tools.",
        ) from exc
    
async def disconnect_mcp_server(
    db: AsyncSession,
    owner_id: UUID,
    server_id: UUID,
) -> MCPServer:
        result = await db.execute(
               select(
                   MCPServer
               ).where(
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
        
        server.status = "disconnected"
        
        await db.commit()
        await db.refresh(server)
        return server

async def reconnect_mcp_server(
   db: AsyncSession,
   owner_id: UUID,
   server_id: UUID,
   *,
   claimed: bool = False,
) -> dict:
    
    result = await db.execute(
        select(
            MCPServer
        ).where(
            MCPServer.id == server_id,
            MCPServer.owner_id == owner_id,
        ).with_for_update()
    )
    
    server = result.scalar_one_or_none()
    
    if server is None:
        raise HTTPException(
            status_code=404,
            detail="MCP server not found.",
        )

    if server.status == "connecting" and not claimed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="MCP server connection is already in progress.",
        )
    if server.status == "disabled":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This MCP server is disabled.",
        )

    if claimed:
        if server.status != "connecting":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="MCP server recovery claim is no longer active.",
            )
    else:
        server.status = "connecting"
        await db.commit()

    try:
        tools = await sync_mcp_tools(
            db=db,
            owner_id=owner_id,
            server_id=server_id,
        )
        
        server.status = "connected"
        server.retry_count = 0
        server.next_retry_at = None
        server.last_error = None
        server.last_connected_at = datetime.now(timezone.utc)
        server.last_checked_at = server.last_connected_at
        
        await db.commit()
        await db.refresh(server)
        
        return {
            "server_id": str(server.id),
            "name": server.name,
            "status": server.status,
            "discovered_tools": sum(
                1 for tool in tools if tool.is_available
            ),
            "message":"MCP server reconnected successfully .",
        }
    
    except Exception as exc:
        await db.rollback()
        
        result = await db.execute(
            select(MCPServer).where(
                MCPServer.id == server_id,
                MCPServer.owner_id == owner_id,
                
            )
        )
        server = result.scalar_one_or_none()
        
        if server is not None:
            now = datetime.now(timezone.utc)
            server.status = "error"
            server.last_error = sanitize_error_message(str(exc))
            server.last_checked_at = now
            _schedule_next_retry_if_due(server, now)
            await db.commit()
        
        if isinstance(exc, HTTPException):
            raise
        
        raise HTTPException(
            status_code=502,
            detail="MCP server reconnection failed.",
        ) from exc


async def check_mcp_server_health(
    db: AsyncSession,
    owner_id: UUID,
    server_id: UUID,
) -> dict:
    """Perform a live FastMCP tool-list request and persist its result."""
    result = await db.execute(
        select(MCPServer)
        .where(MCPServer.id == server_id, MCPServer.owner_id == owner_id)
        .with_for_update()
    )
    server = result.scalar_one_or_none()
    if server is None:
        raise HTTPException(status_code=404, detail="MCP server not found.")
    if server.status in {"connecting", "disabled"}:
        raise HTTPException(
            status_code=409,
            detail=f"MCP server cannot be checked while status is '{server.status}'.",
        )

    now = datetime.now(timezone.utc)
    server.status = "connecting"
    server.last_checked_at = now
    await db.commit()
    try:
        tools = await discover_server_tools(server)
    except Exception as exc:
        result = await db.execute(
            select(MCPServer)
            .where(MCPServer.id == server_id, MCPServer.owner_id == owner_id)
            .with_for_update()
        )
        server = result.scalar_one_or_none()
        if server is None:
            raise HTTPException(status_code=404, detail="MCP server not found.")
        server.status = "error"
        server.last_checked_at = now
        server.last_error = sanitize_error_message(str(exc))
        if server.retry_count < 5:
            server.retry_count += 1
            delay_seconds = min(
                BASE_RETRY_SECONDS * (2 ** (server.retry_count - 1)),
                MAX_RETRY_SECONDS,
            )
            server.next_retry_at = now + timedelta(seconds=delay_seconds)
        else:
            server.next_retry_at = None
        await db.commit()
        return {
            "server_id": str(server.id),
            "name": server.name,
            "status": server.status,
            "healthy": False,
            "last_checked_at": server.last_checked_at,
            "last_error": server.last_error,
        }

    result = await db.execute(
        select(MCPServer)
        .where(MCPServer.id == server_id, MCPServer.owner_id == owner_id)
        .with_for_update()
    )
    server = result.scalar_one_or_none()
    if server is None:
        raise HTTPException(status_code=404, detail="MCP server not found.")
    server.status = "connected"
    server.retry_count = 0
    server.next_retry_at = None
    server.last_error = None
    server.last_checked_at = now
    server.last_connected_at = now
    await db.commit()
    return {
        "server_id": str(server.id),
        "name": server.name,
        "status": server.status,
        "healthy": True,
        "available_tools": len(tools),
        "last_checked_at": server.last_checked_at,
        "last_error": None,
    }

async def mark_server_connecting(
    db: AsyncSession,
    server_id: UUID,
    owner_id: UUID,
) -> MCPServer:
    server = await get_owned_mcp_server(db, owner_id, server_id)

    if server.status == "disabled":
        raise HTTPException(
            status_code=409,
            detail="This MCP server is disabled.",
        )

    server.status = "connecting"
    server.last_error = None

    await db.commit()
    await db.refresh(server)

    return server

async def mark_server_connected(
    db: AsyncSession,
    server_id: UUID,
    owner_id: UUID,
) -> MCPServer:
    server = await get_owned_mcp_server(db, owner_id, server_id)

    now = datetime.now(timezone.utc)

    server.status = "connected"
    server.last_connected_at = now
    server.last_checked_at = now
    server.last_error = None
    server.retry_count = 0
    server.next_retry_at = None

    await db.commit()
    await db.refresh(server)

    return server

async def mark_server_error(
    db: AsyncSession,
    server_id: UUID,
    owner_id: UUID,
    error: str,
) -> MCPServer:
    server = await get_owned_mcp_server(db, owner_id, server_id)

    now = datetime.now(timezone.utc)

    server.status = "error"
    server.last_error = sanitize_error_message(error)
    server.last_checked_at = now
    server.retry_count += 1

    delay_seconds = min(
        BASE_RETRY_SECONDS * (2 ** (server.retry_count - 1)),
        MAX_RETRY_SECONDS,
    )
    server.next_retry_at = now + timedelta(
        seconds=delay_seconds
    )

    await db.commit()
    await db.refresh(server)

    return server
