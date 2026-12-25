from langchain_core.messages import AIMessage, ToolMessage

def extract_mcp_metadata(messages: list) -> list[dict]:
    """
    Extract MCP tool execution details from agent messages.
    """
    tool_calls = []
    tool_results = {}
    
    for message in messages:
        if isinstance(message, AIMessage):
            for call in message.tool_calls:
                tool_calls.append({
                    "tool_call_id": call.get("id"),
                    "tool_name": call.get("name"),
                    "status": "requested",
                })
        elif isinstance(message, ToolMessage):
            tool_results[message.tool_call_id] = {
                "status": "completed",
                "result_summary": str(message.content)[:1000],
            }
    
    for call in tool_calls:
        result = tool_results.get(
            call["tool_call_id"]
        )
        if result:
            call.update(result)
    return tool_calls