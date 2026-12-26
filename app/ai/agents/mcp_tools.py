from uuid import UUID
import re
from langchain_core.tools import StructuredTool
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database.session import AsyncSessionLocal
from app.models.mcp_server import MCPServer
from app.models.mcp_tool import MCPTool
from app.services.mcp_direct_execution_service import (
    execute_readonly_tool,
)
from pydantic import BaseModel, Field, create_model
from typing import Any, Literal
def json_schema_to_pydentic(
  schema: dict,
  model_name: str,  
) -> type[BaseModel]:
    
    """
    Convert a supported MCP JSON Schema object into a Pydantic model.

    Unsupported schema types are rejected rather than silently
    exposing an incorrectly validated tool.
    """
    
    if not isinstance(schema, dict):
        raise ValueError("Tool input schema must be an object.")
    if schema.get("type", "object") != "object":
        raise ValueError("MCP tool input schema must have type 'object'.")
    
    properties = schema.get("properties", {})
    required_fields = set(schema.get("required", []))
    
    if not isinstance(properties, dict):
        raise ValueError("Invalid MCP tool properties.")
    
    fields: dict[str, Any] = {}
    
    for field_name,field_schema in properties.items():
        if not isinstance(field_schema, dict):
             raise ValueError(f"Invalid schema for field: {field_name}")
        
        field_type = field_schema.get("type", "string")
        type_map = {
            "string": str,
            "integer": int,
            "number": float,
            "boolean": bool,
            "object": dict[str, Any],
            "array": list[Any],
        } 
        if field_type not in type_map:
            raise ValueError(
                f"Unsupported JSON Schema type '{field_type}' "
                f"for field '{field_name}'."
            )
        python_type = type_map[field_type]
        enum_values = field_schema.get("enum")
        if enum_values is not None:
            if not isinstance(enum_values, list) or not enum_values:
                 raise ValueError(f"Invalid enum for field: {field_name}")
            
            python_type = Literal.__getitem__(tuple(enum_values))
        
        description = field_schema.get("descripton", "")
        if field_name in required_fields:
            default = ...
        else: 
            default = field_schema.get("default", None)
            
            if default is None:
                python_type = python_type | None
        
        fields[field_name] = (
            python_type,
            Field(default=default, description=description)
        )   
    return create_model(model_name, **fields)

async def build_mcp_langchain_tools(
    owner_id: UUID
) -> list[StructuredTool]:
    
 async with AsyncSessionLocal() as db: 
    
    server_result = await db.execute(
        select(MCPServer).where(
            MCPServer.owner_id == owner_id,
            MCPServer.status == "connected",
        )
    )
    
    servers = list(server_result.scalars().all())
    tool_configs = []
    for server in servers:
        tool_result = await db.execute(
            select(MCPTool).where(
                MCPTool.mcp_server_id == server.id,
                MCPTool.enabled.is_(True),
                MCPTool.risk_level == "read",
                MCPTool.requires_approval.is_(False),
            )
        )
        
        registered_tools = list(tool_result.scalars().all())
        
        for registered_tool in registered_tools:
            
            tool_configs.append({
             "server_id" : server.id,
             "tool_id": registered_tool.id,
             "name" : registered_tool.name,
             "description" : (
                registered_tool.description 
                or "Reviewed read-only MCP tool."
            ),
             "input_schema" : registered_tool.input_schema or {}   
            })

            
    langchain_tools = []    
    
    for config in tool_configs:
        server_id = config['server_id']
        tool_id = config['tool_id']
        tool_name = config['name']    
        
        safe_name = re.sub(
            r"[^a-zA-Z0-9_-]",
            "_",
            tool_name
        )
        
        args_schema = json_schema_to_pydentic(
            config['input_schema'],
            model_name=f"MCPArgs_{tool_id.hex[:8]}_{safe_name}",
        )
        async def execute_tool(
            server_id = server_id,
            tool_id = tool_id,
            **arguments,
        ):
          
         async with AsyncSessionLocal() as db: 
            return await execute_readonly_tool(
                db,
                owner_id=owner_id,
                server_id=server_id,
                tool_id=tool_id,
                arguments=arguments,
            )
            
        langchain_tools.append(
             StructuredTool(
                name=f"chatpilot_{server_id.hex[:8]}_{safe_name}",
                description=config["description"],
                args_schema=args_schema,
                coroutine=execute_tool, 
            )
        )
    return langchain_tools
