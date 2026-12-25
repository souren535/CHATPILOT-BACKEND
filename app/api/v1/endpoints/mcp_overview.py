from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.mcp_overview import MCPServerOverview
from app.services.mcp_overview_service import (
    get_mcp_server_overview,
)

router = APIRouter(
    prefix="/mcp/servers",
    tags=["MCP Overview"],
)


@router.get(
    "/{server_id}/overview",
    response_model=MCPServerOverview,
)
async def server_overview(
    server_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await get_mcp_server_overview(
        db,
        current_user.id,
        server_id,
    )