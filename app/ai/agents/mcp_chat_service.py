from uuid import UUID

from langchain_core.messages import HumanMessage, AIMessage

from app.ai.agents.mcp_graph import build_mcp_graph
from app.ai.llm.content import extract_text_content

async def run_mcp_agent(
    owner_id: UUID,
    conversation_messages: list,
    user_message: str,
) -> str:
    """
    Execute the MCP agent for an authenticated user.
    """
    graph = await build_mcp_graph(owner_id)
    
    messages = [
        *conversation_messages,
        HumanMessage(content=user_message),
    ]
    
    result = await graph.ainvoke(
        {
            "messages":messages
        },
        config={
            "recursion_limit": 10,
        },
    )
    
    final_messages = result.get("messages", [])
    
    for message in reversed(final_messages):
        if isinstance(message, AIMessage):
            content = extract_text_content(message.content)
            if content:
                return content
    
    return "I couldn't generate a final response from the MCP agent."
