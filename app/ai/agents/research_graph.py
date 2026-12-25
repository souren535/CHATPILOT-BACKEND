from typing import Literal

from langgraph.graph import StateGraph, START, END

from app.ai.agents.state import ResearchState
from app.ai.agents.router import router_research_source
from app.ai.agents.nodes import (
    document_research_node,
    web_research_node,
    synthesis_node,
)

async def source_router_node(state: ResearchState) -> dict:
    selected_source = router_research_source(state)
    
    return {
        "source_mode": selected_source
    }
    

def route_after_selection(state: ResearchState) -> Literal["documents", "web"]:
    if state["source_mode"] == "web":
        return "web"
    
    return "documents"

def route_after_documents(state: ResearchState) -> Literal["web", "synthesis"]:
    if state["source_mode"] == "both":
        return "web"
    
    return "synthesis"

def build_research_graph(checkpointer=None, mcp_tools=None):
    
    graph = StateGraph(ResearchState)
    
    graph.add_node("source_router", source_router_node)
    graph.add_node("document", document_research_node)
    graph.add_node("web", web_research_node)
    graph.add_node("synthesis", synthesis_node)
    
    graph.add_edge(START, "source_router")
    graph.add_conditional_edges(
        "source_router", route_after_selection,
        {
            "documents": "document",
            "web": "web"
        },
    )
    
    graph.add_conditional_edges(
        "document",
        route_after_documents,
        {
            "web": "web",
            "synthesis": "synthesis",
        },
    )
    
    graph.add_edge("web", "synthesis")
    graph.add_edge("synthesis", END)
    
    return graph.compile(checkpointer=checkpointer)

