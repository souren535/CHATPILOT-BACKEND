from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tool_approval import ToolApproval


APPROVAL_EXPIRY_MINUTES = 10

async def create_tool_approval(
    db: AsyncSession,
    owner_id: UUID,
    conversation_id: UUID | None,
    server_id: UUID,
    tool_name: str,
    arguments: dict,
):
    
    approval = ToolApproval(
        owner_id=owner_id,
        conversation_id=conversation_id,
        mcp_server=server_id,
        tool_name=tool_name,
        arguments=arguments,
        status="pending",
        expires_at=(
            datetime.now(timezone.utc)
            + timedelta(minutes=APPROVAL_EXPIRY_MINUTES)
        ),
    )
    
    db.add(approval)
    await db.commit()
    await db.refresh(approval)
    
    return approval

async def approve_tool_execution(
    db: AsyncSession,
    approval_id: UUID,
    owner_id: UUID,
) -> ToolApproval:
    result = await db.execute(
        select(ToolApproval)
        .where(ToolApproval.id == approval_id,
               ToolApproval.owner_id == owner_id,
               ).with_for_update()
    )
    approval = result.scalar_one_or_none()
    
    if approval is None:
        raise HTTPException(
            status_code=404,
            detail="Approval request not found.",
        )
    if approval.status != "pending":
        raise HTTPException(
            status_code=409,
            detail="This approval request has already been resolved.",
        )
    
    now = datetime.now(timezone.utc)
    
    if approval.expires_at <= now:
        approval.status = "expired"
        await db.commit()
        
        raise HTTPException(
            status_code=410,
            detail="Approval request has expired.",
        )
    
    approval.status = "approved"
    approval.resolved_at = now
    
    await db.commit()
    await db.refresh()
    return approval

async def reject_tool_execution(
    db: AsyncSession,
    approval_id: UUID,
    owner_id: UUID,
    reason: str | None = None,
) -> ToolApproval:
    
    result = await db.execute(
        select(ToolApproval).where(
            ToolApproval.id == approval_id,
            ToolApproval.owner_id == owner_id,
        ).with_for_update()
    )
    
    approval = result.scalar_one_or_none()
    
    if approval is None:
        raise HTTPException(
            status_code=404,
            detail="Approval request not found.",
        )
    
    if approval.status != "pending":
        raise HTTPException(
            status_code=409,
            detail="This approval request has already been resolved.",
        )
    
    now = datetime.now(timezone.utc)
    
    if approval.expires_at <= now:
        approval.status = "expired"
        await db.commit()
        
        raise HTTPException(
            status_code=410,
            detail="Approval request has expired.",
        )
    
    approval.status = "rejected"
    approval.rejection_reason = reason
    approval.resolved_at = now
    
    await db.commit()
    await db.refresh(approval)
    
    return approval
    

