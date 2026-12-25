from functools import lru_cache
from tavily import AsyncTavilyClient
from app.core.config import settings


@lru_cache
def get_tavily_client() -> AsyncTavilyClient:
    return AsyncTavilyClient(
        api_key=settings.TAVILY_API_KEY
    )
    
async def search_web(
    query: str, 
    max_results: int = 5, 
    topic: str = "general", 
    time_range: str | None = None
):
    client = get_tavily_client()
    
    response = await client.search(
        query=query,
        search_depth="basic",
        topic=topic,
        max_results=max_results,
        time_range=time_range,
        include_answer=False,
        include_raw_content=False
    )
    
    
    normalized_results = []
    
    for item in response.get("results", []):
        normalized_results.append({
            "title": item.get("title"),
            "url": item.get("url"),
            "content": item.get("content"),
            "score": item.get("score"),
            "published_date": item.get("published_date"),
        })
    
    return {
        "query": query,
        "total_results": len(normalized_results),
        "results": normalized_results
    }