from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.mcp_server import MCPServer
from app.models.conversation import Conversation
from app.models.tool_execution_log import ToolExecutionLog

async def get_execution_history(
    db: AsyncSession,
    owner_id: UUID,
    conversation_id: UUID | None = None,
    server_id: UUID | None = None,
    tool_name: str | None = None,
    status: str | None = None,
    limit: int = 50,
    offset: int = 0,
):
    if conversation_id is not None:
        conversation_result = await db.execute(
            select(Conversation.id).where(
                Conversation.id == conversation_id,
                Conversation.owner_id == owner_id,
            )
        )
        if conversation_result.scalar_one_or_none() is None:
            raise HTTPException(404, "Conversation not found.")

    if server_id is not None:
        server_result = await db.execute(
            select(MCPServer.id).where(
                MCPServer.id == server_id,
                MCPServer.owner_id == owner_id,
            )
        )
        
        if server_result.scalar_one_or_none() is None:
            raise HTTPException(404, "MCP server not found.")
        
    query = select(ToolExecutionLog).where(
            ToolExecutionLog.owner_id == owner_id
    )

    if conversation_id is not None:
        query = query.where(ToolExecutionLog.conversation_id == conversation_id)
        
    if server_id is not None:
        query = query.where(
            ToolExecutionLog.mcp_server_id == server_id
        )
        
    if tool_name:
        query = query.where(
            ToolExecutionLog.tool_name == tool_name
        )
        
    if status:
        query = query.where(
            ToolExecutionLog.status == status
        )
        
    query = (
        query.order_by(
            ToolExecutionLog.started_at.desc()
        ).offset(offset).limit(limit)
    )
    
    result = await db.execute(query)
    
    return list(result.scalars().all())

async def get_execution_log(
    db: AsyncSession,
    owner_id: UUID,
    log_id: UUID
):
    result = await db.execute(
        select(ToolExecutionLog).where(
            ToolExecutionLog.id == log_id,
            ToolExecutionLog.owner_id == owner_id,
        )
    )
    
    log = result.scalar_one_or_none()
    
    if log is None:
        raise HTTPException(404, "Execution log not found.")
    
    return log
