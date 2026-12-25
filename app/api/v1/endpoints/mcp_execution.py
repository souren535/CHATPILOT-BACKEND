from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.mcp_execution import MCPToolExecuteRequest
from app.services.mcp_direct_execution_service import (
    execute_readonly_tool,
)

router = APIRouter(
    prefix="/mcp",
    tags=["MCP Execution"],
)


@router.post("/execute")
async def execute_mcp_tool(
    payload: MCPToolExecuteRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await execute_readonly_tool(
        db=db,
        owner_id=current_user.id,
        server_id=payload.mcp_server_id,
        tool_id=payload.tool_id,
        arguments=payload.arguments,
        conversation_id=payload.conversation_id,
    )
