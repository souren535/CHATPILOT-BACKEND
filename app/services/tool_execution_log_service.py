import json
import re
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from fastapi.encoders import jsonable_encoder

from app.database.session import AsyncSessionLocal
from app.models.tool_execution_log import ToolExecutionLog


MAX_SUMMARY_CHARS = 1200
MAX_ERROR_CHARS = 1000
_SENSITIVE_KEY_PARTS = (
    "password",
    "secret",
    "token",
    "apikey",
    "authorization",
    "cookie",
    "credential",
    "privatekey",
)
_SENSITIVE_TEXT_PATTERNS = (
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+"),
    re.compile(
        r"(?i)([\"']?)(password|secret|token|api[_-]?key|authorization|cookie|credential)"
        r"\1(\s*[=:]\s*)(\"[^\"]*\"|'[^']*'|[^\s,;}]+)"
    ),
    re.compile(r"(?i)(https?://)[^/@\s:]+:[^/@\s]+@"),
)


def _redact_text(value: str) -> str:
    redacted = value
    redacted = _SENSITIVE_TEXT_PATTERNS[0].sub("Bearer [REDACTED]", redacted)
    redacted = _SENSITIVE_TEXT_PATTERNS[1].sub(
        r"\1\2\1\3[REDACTED]", redacted
    )
    redacted = _SENSITIVE_TEXT_PATTERNS[2].sub(r"\1[REDACTED]@", redacted)
    return redacted


def sanitize_error_message(value: str, limit: int = MAX_ERROR_CHARS) -> str:
    return _redact_text(value)[:limit]


def _redact_sensitive_values(value):
    if isinstance(value, dict):
        redacted = {}
        for key, nested_value in value.items():
            normalized_key = "".join(
                character for character in str(key).lower()
                if character.isalnum()
            )
            if any(part in normalized_key for part in _SENSITIVE_KEY_PARTS):
                redacted[key] = "[REDACTED]"
            else:
                redacted[key] = _redact_sensitive_values(nested_value)
        return redacted
    if isinstance(value, list):
        return [_redact_sensitive_values(item) for item in value]
    if isinstance(value, tuple):
        return [_redact_sensitive_values(item) for item in value]
    if isinstance(value, str):
        return _redact_text(value)
    return value


def _bounded_summary(value, limit: int = MAX_SUMMARY_CHARS) -> str:
    redacted = _redact_sensitive_values(jsonable_encoder(value))
    if isinstance(redacted, str):
        serialized = redacted
    else:
        try:
            serialized = json.dumps(redacted, ensure_ascii=False, default=str)
        except Exception:
            serialized = _redact_text(str(redacted))

    if len(serialized) > limit:
        return serialized[:limit - 1] + "…"
    return serialized


async def create_execution_log(
    owner_id: UUID,
    approval_id: UUID | None,
    server_id: UUID | None,
    tool_name: str,
    arguments: dict,
    conversation_id: UUID | None = None,
) -> ToolExecutionLog:
    async with AsyncSessionLocal() as db:
        log = ToolExecutionLog(
            owner_id=owner_id,
            conversation_id=conversation_id,
            approval_id=approval_id,
            mcp_server_id=server_id,
            tool_name=tool_name,
            arguments=_redact_sensitive_values(arguments),
            status="running",
        )
        db.add(log)
        await db.commit()
        await db.refresh(log)
        return log


async def finish_execution_log(
    log_id: UUID,
    status: str,
    result_summary=None,
    error_message: str | None = None,
) -> None:
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(ToolExecutionLog).where(ToolExecutionLog.id == log_id)
        )
        log = result.scalar_one_or_none()
        if log is None:
            return

        log.status = status
        log.result_summary = (
            _bounded_summary(result_summary)
            if result_summary is not None
            else None
        )
        log.error_message = (
            sanitize_error_message(error_message)
            if error_message is not None
            else None
        )
        log.completed_at = datetime.now(timezone.utc)
        await db.commit()


async def fail_execution_log(
    log_id: UUID,
    error_message: str,
) -> None:
    await finish_execution_log(
        log_id=log_id,
        status="failed",
        error_message=error_message,
    )


async def list_execution_history(
    db,
    owner_id: UUID,
    conversation_id: UUID | None = None,
    server_id: UUID | None = None,
    limit: int = 50,
    offset: int = 0,
):
    query = select(ToolExecutionLog).where(
        ToolExecutionLog.owner_id == owner_id
    )

    if conversation_id:
        query = query.where(ToolExecutionLog.conversation_id == conversation_id)

    if server_id:
        query = query.where(ToolExecutionLog.mcp_server_id == server_id)

    query = (
        query.order_by(ToolExecutionLog.started_at.desc())
        .limit(limit)
        .offset(offset)
    )
    result = await db.execute(query)
    return result.scalars().all()
