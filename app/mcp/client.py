import httpx2
from fastmcp import client 
from fastmcp.client.transports import StreamableHttpTransport
from app.mcp.credentials import decrypt_credential
from app.mcp.security import validate_mcp_url


def _mcp_http_client_factory(
    *,
    headers=None,
    auth=None,
    follow_redirects=False,
    timeout=None,
    **kwargs,
):
    # Never follow a redirect away from the validated, allowlisted host.
    return httpx2.AsyncClient(
        headers=headers,
        auth=auth,
        follow_redirects=False,
        timeout=timeout or httpx2.Timeout(30.0, read=300.0),
        verify=True,
        trust_env=False,
    )

def build_mcp_client(server):
    """
        Build a FastMCP client for a registered remote server.

        This initial implementation supports Streamable HTTP.
    """
    if server.transport != "streamable_http":
        raise ValueError(
            "Only Streamable HTTP is supported in this implementation."
        )
    
    config = server.connection_config or {}
    url = config.get("url")
    
    if not isinstance(url, str):
         raise ValueError("MCP server URL is missing.")
    
    validate_mcp_url(url)
    
    if not url.startswith("https://"):
        raise ValueError(
            "Remote MCP connections must use HTTPS."
        )
    
    credentials = {}
    
    if server.encrypted_credentials:
        credentials = decrypt_credential(
            server.encrypted_credentials
        )
    
    headers = credentials.get("headers", {})
    
    if not isinstance(headers, dict):
        raise ValueError("Invalid MCP authentication headers.")
    
    if not all(
        isinstance(key, str) and isinstance(value, str)
        for key, value in headers.items()
    ):
        raise ValueError("MCP headers must contain strings.")
    
    transport = StreamableHttpTransport(
        url=url,
        headers=headers,
        httpx_client_factory=_mcp_http_client_factory,
    )
    
    return client(transport)


def _tool_input_schema(tool):
    for attribute in ("inputSchema", "inputschema", "input_schema"):
        schema = getattr(tool, attribute, None)
        if schema is not None:
            return schema
    return None


async def discover_server_tools(server):
    """
     Connect to an MCP server and retrieve its tools.
    """
    client = build_mcp_client(server)
    
    async with client:
        tools = await client.list_tools()
        return [{
                "name": tool.name,
                "description": tool.description,
                "input_schema": _tool_input_schema(tool),
        } for tool in tools]
    

async def execute_server_tool(
    server,
    tool_name: str,
    arguments: dict,
):
    
    """
     Execute one tool on a registered MCP server.
    """
    client = build_mcp_client(server)
    
    async with client:
        result = await client.call_tool(
            tool_name,
            arguments,
        )
        return result
