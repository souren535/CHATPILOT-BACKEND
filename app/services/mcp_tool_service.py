
import json
from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.mcp_server import MCPServer
from app.models.mcp_tool import MCPTool
from app.mcp.client import discover_server_tools
from app.schemas.mcp_tool import MCPToolListResponse
from app.mcp.risk_classifier import classify_tool_risk
MAX_SCHEMA_BYTES = 100_000

def validate_discovered_Tool(tool: dict) -> dict:
    """Validate untrusted metadata returned by an MCP server."""\
    
    name = tool.get("name")
    description = tool.get("description")
    input_schema = tool.get("input_schema")
    
    if not isinstance(name, str) or not name.strip():
         raise ValueError("Tool name must be a non-empty string.")
    
    if len(name) > 150:
          raise ValueError("Tool name exceeds 150 characters.")
    
    if not isinstance(input_schema, dict):
        raise ValueError(f"Invalid input schema for tool: {name}")
    
    if description is not None and not isinstance(description, str):
        raise ValueError(f"Invalid description for tool: {name}")
    try:
        schema_size = len(
            json.dumps(input_schema, allow_nan=False).encode("utf-8")
        )
    except (TypeError, ValueError):
        raise ValueError(f"Schema is not valid JSON for tool: {name}")
    
    if schema_size > MAX_SCHEMA_BYTES:
          raise ValueError(f"Schema is too large for tool: {name}")
    
    if input_schema.get("type") not in (None, "object"):
        raise ValueError(f"Tool schema must describe an object: {name}")
    
    return {
        "name": name,
        "description": description,
        "input_schema": input_schema,
    }

async def sync_mcp_tools(
    db: AsyncSession,
    owner_id: UUID,
    server_id: UUID,
) -> list[MCPTool]:
    """Discover remote tools and synchronize their database records."""
    
    result = await db.execute(
        select(MCPServer).where(
            MCPServer.id == server_id,
            MCPServer.owner_id == owner_id
        )
    ) 
    
    server = result.scalar_one_or_none()
    
    if server is None:
        raise HTTPException(status_code=404, detail="MCP server not found.")
    
    try:
        discovered_tools = await discover_server_tools(server)
        
        validated_tools = [
            validate_discovered_Tool(tool)
            for tool in discovered_tools
        ]
        
        names = [tool["name"] for tool in validated_tools]
        
        if len(names) != len(set(names)):
             raise ValueError("MCP server returned duplicate tool names.")
        
        existing_result = await db.execute(
            select(MCPTool).where(
                MCPTool.mcp_server_id == server_id
            )
        ) 
        existing_tools = {
            tool.name: tool
            for tool in existing_result.scalars().all()
        }
        
        now = datetime.now(timezone.utc)
        
        for discovered in validated_tools:
            name = discovered["name"]
            existing = existing_tools.get(name)
            
            if existing:
                existing.description = discovered["description"]
                existing.input_schema = discovered["input_schema"]
                existing.is_available = True
                existing.discovered_at = now
                existing.updated_at = now
            
            else:
                risk = classify_tool_risk(
                    discovered['name'],
                    discovered['description'],
                )
                
                db.add(
                    MCPTool(
                        mcp_server_id=server_id,
                        name=name,
                        description=discovered["description"],
                        input_schema=discovered["input_schema"],
                        risk_level=risk.level,
                        enabled=False,
                        requires_approval=True,
                        is_available=True,
                        discovered_at=now,
                        updated_at=now,
                    )
                )
        discovered_names = set(names)
        
        for name, existing in existing_tools.items():
            if name not in discovered_names:
                existing.is_available = False
                existing.updated_at = now
                
        await db.commit()
        
        result = await db.execute(
            select(MCPTool).where(
                MCPTool.mcp_server_id == server_id
            ).order_by(MCPTool.name)
        )
        
        return list(result.scalars().all())
    except Exception:
        await db.rollback()
        raise
    
async def list_mcp_tools(
        db: AsyncSession,
        server_id: UUID,
        available_only: bool,
        owner_id: UUID,
):
    
    server_result = await db.execute(
            select(MCPServer).where(
                MCPServer.id == server_id,
                MCPServer.owner_id == owner_id,
            )
        )
    server = server_result.scalar_one_or_none()

    if server is None:
        raise HTTPException(
            status_code=404,
            detail="MCP server not found.",
        )
    
    query = select(MCPTool).where(
        MCPTool.mcp_server_id == server_id
    )
    
    if available_only:
        query = query.where(MCPTool.is_available.is_(True))   
    query = query.order_by(MCPTool.name)
    
    result = await db.execute(query)
    tools = list(result.scalars().all())
    
    return MCPToolListResponse(
            server_id=server_id,
            total=len(tools),
            tools=tools,
        )
