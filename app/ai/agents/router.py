from typing import Literal

def router_research_source(
    state: dict,
) -> Literal["documents", "web", "both"]:
    
    question = state["question"].lower()
    
    requested_mode = state.get("source_mode")
    
    if requested_mode in {'documents', 'web','both'}:
        return requested_mode
    
    web_keywords = [
        "latest",
        "current",
        "today",
        "recent",
        "news",
        "2027",
        "2026",
        "2025",
        "on the internet",
        "online",
    ]
    
    if any(keyword in question for keyword in web_keywords):
        return "both"
    return "documents"
   
