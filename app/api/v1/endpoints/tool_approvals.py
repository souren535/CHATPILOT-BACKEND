from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.tool_approval import (
    ToolApprovalCreate,
    ToolApprovalRejectRequest,
    ToolApprovalResponse,
)
from app.services.tool_approval_service import (
    create_approval_request,
    list_pending_approvals,
    decide_approval,
)
from app.services.mcp_tool_execution_service import execute_approved_tool

router = APIRouter(
    prefix="/tool-approvals",
    tags=["Tool Approvals"],
)

@router.post("", response_model=ToolApprovalResponse, status_code=201)
async def create_approval(
    payload: ToolApprovalCreate,
    db: AsyncSession =Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await create_approval_request(
        db, current_user.id, payload 
    )

@router.get("", response_model=list[ToolApprovalResponse])
async def get_pending_approvals(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return await list_pending_approvals(
        db,
        current_user.id
    )

@router.post(
    "/{approval_id}/approve",
    response_model=ToolApprovalResponse,
)
async def approve_tool(
    approval_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await decide_approval(
        db,
        owner_id=current_user.id,
        approval_id=approval_id,
        decision="approved",
    )


@router.post(
    "/{approval_id}/reject",
    response_model=ToolApprovalResponse,
)
async def reject_tool(
    approval_id: UUID,
    payload: ToolApprovalRejectRequest | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await decide_approval(
        db,
        owner_id=current_user.id,
        approval_id=approval_id,
        decision="rejected",
        rejection_reason=(
            payload.rejection_reason if payload is not None else None
        ),
    )
    
@router.post("/{approval_id}/execute")
async def execute_approval(
    approval_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await execute_approved_tool(
        db=db,
        owner_id=current_user.id,
        approval_id=approval_id,
    )
