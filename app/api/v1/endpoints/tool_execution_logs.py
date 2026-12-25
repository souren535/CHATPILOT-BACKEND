from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.tool_execution_log import ToolExecutionLogResponse
from app.services.tool_execution_history_service import (
    get_execution_history,
    get_execution_log,
)


router = APIRouter(
     prefix="/tool-execution-logs",
    tags=["MCP Execution History"],
)

@router.get("", response_model=list[ToolExecutionLogResponse])
async def list_execution_logs(
    conversation_id: UUID | None = None,
    server_id: UUID | None = None,
    tool_name: str | None = None,
    status: str | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await get_execution_history(
        db=db,
        owner_id=current_user.id,
        conversation_id=conversation_id,
        server_id=server_id,
        tool_name=tool_name,
        status=status,
        limit=limit,
        offset=offset,
    )


@router.get("/{log_id}", response_model=ToolExecutionLogResponse)
async def read_execution_log(
    log_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await get_execution_log(
        db=db,
        owner_id=current_user.id,
        log_id=log_id,
    )
