from datetime import datetime, timezone
from copy import deepcopy
import logging
from uuid import UUID

from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tool_approval import ToolApproval
from app.models.mcp_server import MCPServer
from app.mcp.client import execute_server_tool
from app.mcp.permissions import get_tool_permission
from app.mcp.security.tool_security import (
    requires_human_approval,
    validate_tool_arguments,
)
from app.services.tool_execution_log_service import (
    create_execution_log,
    finish_execution_log,
)

logger = logging.getLogger(__name__)

async def execute_approved_tool(
    db: AsyncSession,
    owner_id: UUID,
    approval_id: UUID
) -> dict:
    
    """Execute only a previously approved MCP operation.
    Arguments are loaded from the database, never from the request."""
    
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
        
    if approval.status != "approved":
        raise HTTPException(
            409,
            "This approval is not available for execution.",
        )

    # Freeze the approved operation before committing the state transition.
    # No execution parameters are accepted from the HTTP request.
    approved_id = approval.id
    approved_server_id = approval.mcp_server_id
    approved_conversation_id = approval.conversation_id
    approved_tool_name = approval.tool_name
    approved_arguments = deepcopy(approval.arguments)
    
    now = datetime.now(timezone.utc)
    
    if approval.expires_at <= now:
        approval.status = "expired"
        approval.resolved_at = now
        await db.commit()
        raise HTTPException(410, "Approval request has expired.")
    
    if approved_server_id is None:
        raise HTTPException(404, "MCP server not found.")

    server_result = await db.execute(
        select(
            MCPServer
        ).where(
            MCPServer.id == approved_server_id,
            MCPServer.owner_id == owner_id
        )
    )
    server = server_result.scalar_one_or_none()
    
    if server is None:
        raise HTTPException(
            404, "MCP server not found."
        )
    if server.status != "connected":
        raise HTTPException(409, "MCP server is not connected.")
    
    tool = await get_tool_permission(
        db=db,
        server_id=server.id,
        tool_name=approved_tool_name,
        lock=True,
    )
    
    validate_tool_arguments(
        arguments=approved_arguments,
        input_schema=tool.input_schema,
    )
    if not requires_human_approval(
        risk_level=tool.risk_level,
        requires_approval=tool.requires_approval,
    ):
        raise HTTPException(
            status_code=409,
            detail="This tool is configured for direct execution, not approval execution.",
        )
    
    approval.status = "executing"
    await db.commit()
    
    try:
        log = await create_execution_log(
            owner_id=owner_id,
            conversation_id=approved_conversation_id,
            approval_id=approved_id,
            server_id=approved_server_id,
            tool_name=approved_tool_name,
            arguments=approved_arguments,
        )

        # Re-read and lock the server and registry rows after the state
        # transition commit so permissions cannot race the remote call.
        server_result = await db.execute(
            select(MCPServer).where(
                MCPServer.id == approved_server_id,
                MCPServer.owner_id == owner_id,
            ).with_for_update()
        )
        server = server_result.scalar_one_or_none()
        if server is None or server.status != "connected":
            raise HTTPException(409, "MCP server is not connected.")

        tool = await get_tool_permission(
            db=db,
            server_id=server.id,
            tool_name=approved_tool_name,
            lock=True,
        )
        validate_tool_arguments(
            arguments=approved_arguments,
            input_schema=tool.input_schema,
        )
        if not requires_human_approval(
            risk_level=tool.risk_level,
            requires_approval=tool.requires_approval,
        ):
            raise HTTPException(
                409,
                "This tool no longer requires approval.",
            )
        tool_result = await execute_server_tool(
            server=server,
            tool_name=approved_tool_name,
            arguments=approved_arguments,
        )

        execution_result = await db.execute(
            select(ToolApproval).where(
                ToolApproval.id == approved_id,
                ToolApproval.owner_id == owner_id,
                ToolApproval.status == "executing",
            ).with_for_update()
        )
        executing_approval = execution_result.scalar_one_or_none()
        if executing_approval is None:
            raise HTTPException(
                409,
                "Approval execution state changed unexpectedly.",
            )
        executing_approval.status = "executed"
        executing_approval.resolved_at = datetime.now(timezone.utc)
        await db.commit()

        try:
            await finish_execution_log(
                log_id=log.id,
                status="success",
                result_summary=tool_result,
            )
        except Exception:
            logger.exception(
                "Could not finalize the audit log for completed MCP execution"
            )

        return {
            "approval_id": str(approved_id),
            "status": "executed",
            "tool_name": approved_tool_name,
            "result": jsonable_encoder(tool_result),
        }
    except Exception as exc:
        await db.rollback()

        if "log" in locals():
            await finish_execution_log(
                log_id=log.id,
                status="failed",
                error_message="MCP tool execution failed.",
            )
        
        failed_result = await db.execute(
            select(ToolApproval).where(
                ToolApproval.id == approved_id,
                ToolApproval.owner_id == owner_id,
                ToolApproval.status == "executing",
            )
        )
        failed_approval = failed_result.scalar_one_or_none()
        if failed_approval is not None:
            failed_approval.status = "failed"
        await db.commit()

        if isinstance(exc, HTTPException):
            raise exc
            
        raise HTTPException(
            status_code=502,
            detail="MCP tool execution failed.",
        )
