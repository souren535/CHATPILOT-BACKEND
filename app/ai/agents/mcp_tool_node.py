from langgraph.prebuilt import ToolNode


def build_mcp_tool_node(tools):
    if not tools:
        return None
    return ToolNode(
        tools,
        handle_tool_errors=True,
    )                                  
    