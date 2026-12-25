"""Compatibility import for the scheduled MCP recovery worker."""

from app.mcp.services.recovery_service import recover_failed_servers


async def recover_unhealthy_mcp_servers(_db=None):
    """Run the canonical worker using its own short-lived sessions."""
    return await recover_failed_servers()
