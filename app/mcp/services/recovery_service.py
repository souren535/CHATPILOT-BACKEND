"""Bounded MCP recovery work for a single external scheduler/worker."""

from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import AsyncSessionLocal
from app.models.mcp_server import MCPServer
from app.services.mcp_connection_service import reconnect_mcp_server
from app.services.tool_execution_log_service import sanitize_error_message

MAX_RETRIES = 5
RECOVERY_BATCH_SIZE = 10
BASE_RETRY_SECONDS = 30
MAX_RETRY_SECONDS = 3600
STALE_CONNECTING_SECONDS = 600


def _retry_delay(retry_count: int) -> int:
    return min(BASE_RETRY_SECONDS * (2 ** max(retry_count - 1, 0)), MAX_RETRY_SECONDS)


async def get_servers_for_recovery(db: AsyncSession) -> list[MCPServer]:
    """Lock a bounded batch of failed servers whose retry time has arrived."""
    now = datetime.now(timezone.utc)
    result = await db.execute(
        select(MCPServer)
        .where(
            MCPServer.status == "error",
            MCPServer.retry_count < MAX_RETRIES,
            or_(MCPServer.next_retry_at.is_(None), MCPServer.next_retry_at <= now),
        )
        .order_by(MCPServer.next_retry_at.asc().nullsfirst())
        .limit(RECOVERY_BATCH_SIZE)
        .with_for_update(skip_locked=True)
    )
    return list(result.scalars().all())


async def _release_stale_connecting(db: AsyncSession, now: datetime) -> int:
    """Turn abandoned connection claims back into retryable error state."""
    cutoff = now - timedelta(seconds=STALE_CONNECTING_SECONDS)
    result = await db.execute(
        select(MCPServer)
        .where(
            MCPServer.status == "connecting",
            MCPServer.updated_at <= cutoff,
        )
        .with_for_update(skip_locked=True)
    )
    servers = result.scalars().all()
    for server in servers:
        server.status = "error"
        server.last_checked_at = now
        server.last_error = sanitize_error_message(
            "Connection attempt timed out and was released for recovery."
        )
        if server.retry_count < MAX_RETRIES:
            server.next_retry_at = now + timedelta(
                seconds=_retry_delay(server.retry_count + 1)
            )
        else:
            server.next_retry_at = None
    return len(servers)


async def recover_failed_servers() -> dict[str, int]:
    """Claim and process at most ten eligible servers; schedule externally."""
    now = datetime.now(timezone.utc)
    async with AsyncSessionLocal() as db:
        stale_released = await _release_stale_connecting(db, now)
        servers = await get_servers_for_recovery(db)
        claims: list[tuple[UUID, UUID]] = []
        for server in servers:
            # Consume the attempt at claim time so concurrent scheduler runs
            # cannot exceed the configured consecutive-attempt limit.
            server.retry_count += 1
            server.status = "connecting"
            server.last_checked_at = now
            server.next_retry_at = now + timedelta(
                seconds=_retry_delay(server.retry_count)
            )
            claims.append((server.id, server.owner_id))
        await db.commit()

    recovered = 0
    failed = 0
    for server_id, owner_id in claims:
        try:
            async with AsyncSessionLocal() as db:
                await reconnect_mcp_server(
                    db=db,
                    owner_id=owner_id,
                    server_id=server_id,
                    claimed=True,
                )
            recovered += 1
        except Exception:
            failed += 1

    return {
        "recovered": recovered,
        "failed": failed,
        "stale_released": stale_released,
        "processed": len(claims),
    }
