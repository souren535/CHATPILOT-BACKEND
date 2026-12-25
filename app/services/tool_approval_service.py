from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tool_approval import ToolApproval
from app.models.mcp_server import MCPServer
from app.models.mcp_tool import MCPTool
from app.models.conversation import Conversation
from app.schemas.tool_approval import ToolApprovalCreate
from app.mcp.permissions import get_tool_permission
from app.mcp.security.tool_security import (
    requires_human_approval,
    validate_tool_arguments,
)

APPROVAL_EXPIRY_MINUTES = 5

async def create_approval_request(
    db: AsyncSession,
    owner_id: UUID,
    payload: ToolApprovalCreate
) -> ToolApproval:
    
    server_result = await db.execute(
        select(MCPServer).where(
            MCPServer.id == payload.mcp_server_id,
            MCPServer.owner_id == owner_id,
        )
    )
    
    server = server_result.scalar_one_or_none()
    if server is None:
        raise HTTPException(
            400, "MCP server not found. "
        )

    if server.status != "connected":
        raise HTTPException(409, "MCP server is not connected.")
    
    if payload.conversation_id is not None:
        conversation_result = await db.execute(
            select(Conversation).where(
                Conversation.id == payload.conversation_id,
                Conversation.owner_id == owner_id,
            )
        )
        
        if conversation_result.scalar_one_or_none() is None:
            raise HTTPException(404, "Conversation not found.")
    
    tool = await get_tool_permission(
        db=db,
        server_id=server.id,
        tool_name=payload.tool_name,
        lock=True,
    )

    validate_tool_arguments(
        arguments=payload.arguments,
        input_schema=tool.input_schema,
    )

    if not requires_human_approval(
        risk_level=tool.risk_level,
        requires_approval=tool.requires_approval,
    ):
        raise HTTPException(
        status_code=400,
        detail="This tool does not require approval.",
    )
    
    approval = ToolApproval(
        owner_id=owner_id,
        conversation_id=payload.conversation_id,
        mcp_server_id=payload.mcp_server_id,
        tool_name=payload.tool_name,
        arguments=payload.arguments,
        status="pending",
        expires_at=datetime.now(timezone.utc)
        + timedelta(minutes=APPROVAL_EXPIRY_MINUTES),
    )
    
    db.add(approval)
    await db.commit()
    await db.refresh(approval)
    
    return approval

async def list_pending_approvals(
    db: AsyncSession,
    owner_id: UUID
) -> list[ToolApproval] :
    now = datetime.now(timezone.utc)

    await db.execute(
        update(ToolApproval)
        .where(
            ToolApproval.owner_id == owner_id,
            ToolApproval.status == "pending",
            ToolApproval.expires_at <= now,
        )
        .values(status="expired", resolved_at=now)
    )
    await db.commit()
    
    result = await db.execute(
        select(ToolApproval).where(
            ToolApproval.owner_id == owner_id,
            ToolApproval.status == "pending",
            ToolApproval.expires_at > now,
        ).order_by(ToolApproval.created_at.desc())
    )
    
    return list(result.scalars().all())

async def decide_approval(
    db: AsyncSession,
    owner_id: UUID,
    approval_id: UUID,
    decision: str,
    rejection_reason = None,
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
            404, "Approval request not found."
        )
    
    if approval.status != "pending":
        raise HTTPException(
            409, "Approval has already been resolved."
        ) 
    
    now = datetime.now(timezone.utc)
    
    if approval.expires_at <= now:
        approval.status = "expired"
        approval.resolved_at = now
        await db.commit()
        raise HTTPException(
            410, "Approval request has expired."
        )
    if decision == "approved":
        if approval.mcp_server_id is None:
            raise HTTPException(404, "MCP server not found.")

        server_result = await db.execute(
            select(MCPServer).where(
                MCPServer.id == approval.mcp_server_id,
                MCPServer.owner_id == owner_id,
            )
        )
        server = server_result.scalar_one_or_none()
        if server is None:
            raise HTTPException(404, "MCP server not found.")
        if server.status != "connected":
            raise HTTPException(409, "MCP server is not connected.")

        tool_result = await db.execute(
            select(MCPTool).where(
                MCPTool.mcp_server_id == server.id,
                MCPTool.name == approval.tool_name,
            ).with_for_update()
        )
        tool = tool_result.scalar_one_or_none()
        if tool is None or not tool.enabled or not tool.is_available:
            raise HTTPException(
                409,
                "The approved MCP tool is disabled or unavailable.",
            )

        validate_tool_arguments(
            arguments=approval.arguments,
            input_schema=tool.input_schema,
        )
        if not requires_human_approval(
            risk_level=tool.risk_level,
            requires_approval=tool.requires_approval,
        ):
            raise HTTPException(
                409,
                "This tool no longer requires human approval.",
            )

        approval.status = "approved"
        approval.rejection_reason = None
    elif decision == "rejected":
        approval.status = "rejected"
        approval.rejection_reason = rejection_reason

    else:
        raise HTTPException(400, "Invalid approval decision.")
    
    approval.resolved_at = now
    await db.commit()
    await db.refresh(approval)
    
    return approval

async def expire_old_approvals(db):
    now = datetime.now(timezone.utc)
    
    await db.execute(
        update(ToolApproval)
        .where(
            ToolApproval.status == "pending",
            ToolApproval.expires_at <= now,
        )
        .values(status="expired", resolved_at=now)
    )
    await db.commit()
