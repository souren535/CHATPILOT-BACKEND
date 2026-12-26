from uuid import UUID
import json

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.mcp_server import MCPServer
from app.models.mcp_tool import MCPTool
from app.mcp.client import discover_server_tools


async def sync_server_tools(
  db: AsyncSession,
  owner_id: UUID,
  server_id: UUID,     
) -> list[MCPTool]:
    
    server_result = await db.execute(
        select(MCPServer).where(
            MCPServer.id == server_id,
            MCPServer.owner_id == owner_id,
        )
    )
    
    server = server_result.scalar_one_or_none()
    
    if server is None:
         raise HTTPException(404, "MCP server not found.")
    
    try: 
        discovered_tools = await discover_server_tools(
            server
        )
    except Exception:
        raise HTTPException(
            status_code=502,
            detail="Could not discover tools from the MCP server.",
        )
    
    try: 
        for discovered in discovered_tools:
            name = discovered.get("name")
            description = discovered.get("description")
            input_schema = discovered.get("input_schema") or {}
            
            if not isinstance(name, str) or not name.strip():
                continue
            if not isinstance(input_schema, dict):
                input_schema = {}
            # The remote server controls this metadata. Keep it as passive,
            # bounded JSON data; never derive permissions or execution policy
            # from its contents.
            if not isinstance(description, str):
                description = None
            else:
                description = description[:4000]
            try:
                encoded_schema = json.dumps(input_schema, allow_nan=False)
                if len(encoded_schema.encode("utf-8")) > 65536:
                    input_schema = {}
                else:
                    input_schema = json.loads(encoded_schema)
            except (TypeError, ValueError):
                input_schema = {}
            
            result = await db.execute(
                select(MCPTool).where(
                    MCPTool.mcp_server_id == server_id,
                    MCPTool.name == name,
                )
            )
            
            existing_tool = result.scalar_one_or_none()
            
            if existing_tool:
                existing_tool.description = description
                existing_tool.input_schema = input_schema
            
            else:
                new_tool = MCPTool(
                    mcp_server_id = server_id,
                    name = name,
                    description=description,
                    input_schema = input_schema,
                    risk_level = "unknown",
                    enabled=False,
                    requires_approval=True,
                )
                
                db.add( new_tool)
            
        await db.commit()
    
    except Exception:
        await db.rollback()
        raise
    
    result = await db.execute(
        select(MCPTool).where(
            MCPTool.mcp_server_id == server_id
        ).order_by(MCPTool.name.asc())
    )    
    
    return list(result.scalars().all())
