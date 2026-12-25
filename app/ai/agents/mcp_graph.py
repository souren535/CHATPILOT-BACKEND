from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode, tools_condition

from app.ai.agents.mcp_state import MCPAgentState
from app.ai.agents.mcp_agent import make_mcp_agent_node
from app.ai.agents.mcp_tools import build_mcp_langchain_tools


async def build_mcp_graph(owner_id):
    """
    Build an MCP agent graph with tools scoped to one authenticated user.
    """
    
    tools = await build_mcp_langchain_tools(owner_id)
    
    graph = StateGraph(MCPAgentState)
    
    agent_node = make_mcp_agent_node(tools)
    
    graph.add_node("agent", agent_node)
    graph.add_edge(START, "agent")
    
    if tools:
        graph.add_node(
            "tools", 
            ToolNode(tools, handle_tool_errors=True)
        )
        graph.add_conditional_edges(
            "agent",
            tools_condition,
            {
                "tools": "tools",
                END: END
            },
        )
        
        graph.add_edge("tools", "agent")
    else:
        graph.add_edge("agent", END)
    
    return graph.compile()

    