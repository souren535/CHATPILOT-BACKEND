from pydantic import BaseModel, Field

from typing import Literal

class WebSearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=1000)
    max_results: int = Field(default=5, ge=1, le=10)
    topic: Literal["general", "news", "finance"] = "general"
    time_range: Literal["day", "week", "month", "year"] | None = None
    
class WebSearchReasult(BaseModel):
    title: str | None = None
    url: str
    content:str | None = None
    score: float | None = None
    published_date: str | None = None
    

class WebSearchResponse(BaseModel):
    query: str
    total_results: int
    results: list[WebSearchReasult]