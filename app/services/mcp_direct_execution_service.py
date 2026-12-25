import logging
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation
from app.models.mcp_server import MCPServer
from app.models.mcp_tool import MCPTool
from app.mcp.client import execute_server_tool
from app.mcp.security.tool_security import (
    requires_human_approval,
    validate_tool_arguments,
)
from app.schemas.tool_approval import ToolApprovalCreate
from app.services.tool_approval_service import create_approval_request
from app.services.tool_execution_log_service import (
    create_execution_log,
    finish_execution_log,
)

logger = logging.getLogger(__name__)


async def execute_readonly_tool(
    db: AsyncSession,
    owner_id: UUID,
    server_id: UUID,
    tool_id: UUID,
    arguments: dict,
    conversation_id: UUID | None = None,
):
    server_result = await db.execute(
        select(MCPServer).where(
            MCPServer.id == server_id,
            MCPServer.owner_id == owner_id,
        )
    )
    server = server_result.scalar_one_or_none()

    if server is None:
        raise HTTPException(404, "MCP server not found.")
    if server.status != "connected":
        raise HTTPException(409, "MCP server is not connected.")

    if conversation_id is not None:
        conversation_result = await db.execute(
            select(Conversation.id).where(
                Conversation.id == conversation_id,
                Conversation.owner_id == owner_id,
            )
        )
        if conversation_result.scalar_one_or_none() is None:
            raise HTTPException(404, "Conversation not found.")

    tool_result = await db.execute(
        select(MCPTool).where(
            MCPTool.id == tool_id,
            MCPTool.mcp_server_id == server_id,
        ).with_for_update()
    )
    tool = tool_result.scalar_one_or_none()

    if tool is None:
        raise HTTPException(404, "MCP tool not found.")
    if not tool.enabled or not tool.is_available:
        raise HTTPException(
            status_code=403,
            detail="This MCP tool is disabled or unavailable.",
        )

    validate_tool_arguments(
        arguments=arguments,
        input_schema=tool.input_schema,
    )

    approval_required = requires_human_approval(
        risk_level=tool.risk_level,
        requires_approval=tool.requires_approval,
    )
    if approval_required:
        approval = await create_approval_request(
            db=db,
            owner_id=owner_id,
            payload=ToolApprovalCreate(
                conversation_id=conversation_id,
                mcp_server_id=server_id,
                tool_name=tool.name,
                arguments=arguments,
            ),
        )
        return {
            "status": "awaiting_approval",
            "approval_id": str(approval.id),
            "tool_id": str(tool.id),
            "tool_name": tool.name,
        }

    log = await create_execution_log(
        owner_id=owner_id,
        conversation_id=conversation_id,
        approval_id=None,
        server_id=server_id,
        tool_name=tool.name,
        arguments=arguments,
    )

    try:
        # Recheck both rows immediately before the remote call and retain the
        # tool lock while execution is in progress.
        server_result = await db.execute(
            select(MCPServer).where(
                MCPServer.id == server_id,
                MCPServer.owner_id == owner_id,
            ).with_for_update()
        )
        server = server_result.scalar_one_or_none()
        tool_result = await db.execute(
            select(MCPTool).where(
                MCPTool.id == tool_id,
                MCPTool.mcp_server_id == server_id,
            ).with_for_update()
        )
        tool = tool_result.scalar_one_or_none()

        if server is None or server.status != "connected":
            raise HTTPException(409, "MCP server is not connected.")
        if tool is None or not tool.enabled or not tool.is_available:
            raise HTTPException(
                403,
                "This MCP tool is disabled or unavailable.",
            )

        validate_tool_arguments(
            arguments=arguments,
            input_schema=tool.input_schema,
        )
        if requires_human_approval(
            risk_level=tool.risk_level,
            requires_approval=tool.requires_approval,
        ):
            raise HTTPException(
                409,
                "This MCP tool now requires human approval.",
            )

        result = await execute_server_tool(
            server=server,
            tool_name=tool.name,
            arguments=arguments,
        )
        await db.commit()
        try:
            await finish_execution_log(
                log_id=log.id,
                status="success",
                result_summary=result,
            )
        except Exception:
            logger.exception("Could not finalize MCP execution audit log")
        return {
            "status": "success",
            "tool_name": tool.name,
            "result": result,
        }
    except Exception as exc:
        await db.rollback()
        await finish_execution_log(
            log_id=log.id,
            status="failed",
            error_message="MCP tool execution failed.",
        )
        if isinstance(exc, HTTPException):
            raise
        raise HTTPException(
            status_code=502,
            detail="MCP tool execution failed.",
        ) from exc
