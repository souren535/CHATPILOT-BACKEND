from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.mcp_tool_execution_service import (
    execute_approved_tool as _execute_approved_tool,
)


async def execute_approved_tool(
    db: AsyncSession,
    approval_id: UUID,
    owner_id: UUID,
):
    """Compatibility adapter to the canonical approved execution service."""
    return await _execute_approved_tool(
        db=db,
        owner_id=owner_id,
        approval_id=approval_id,
    )
