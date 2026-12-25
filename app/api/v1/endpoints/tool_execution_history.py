from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.conversation import Conversation
from app.models.user import User
from app.schemas.tool_execution import ToolExecutionResponse
from app.services.tool_execution_history_service import (
    get_execution_history,
)

router = APIRouter(
    prefix="/conversations",
    tags=["MCP Execution History"],
)


@router.get(
    "/{conversation_id}/tool-executions",
    response_model=list[ToolExecutionResponse],
)
async def list_tool_executions(
    conversation_id: UUID,
    limit: int = Query(default=50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conversation_result = await db.execute(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.owner_id == current_user.id,
        )
    )

    conversation = conversation_result.scalar_one_or_none()

    if conversation is None:
        from fastapi import HTTPException

        raise HTTPException(
            status_code=404,
            detail="Conversation not found.",
        )

    return await get_execution_history(
        db=db,
        owner_id=current_user.id,
        conversation_id=conversation_id,
        limit=limit,
    )