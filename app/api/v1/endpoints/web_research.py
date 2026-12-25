import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import ValidationError

from app.api.deps import get_current_user
from app.models.user import User
from app.schemas.web_research import(
    WebSearchRequest,
    WebSearchResponse,
)

from app.services.web_research_service import search_web

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/research",
    tags=["Web Research"],
)


@router.post("/web", response_model=WebSearchResponse)
async def web_search_endpoint(
    data: WebSearchRequest,
    current_user: User = Depends(get_current_user),
):
    
    try:
        return await search_web(
            query=data.query,
            max_results=data.max_results,
            topic=data.topic,
            time_range=data.time_range,
        )
    
    except Exception:
        logger.exception("Web research request failed")
        
        raise HTTPException(
            status_code=502,
            detail="Web research service could not complete your request ."
        )

