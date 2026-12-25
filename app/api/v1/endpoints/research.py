import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.models.project import Project
from app.models.conversation import Conversation
from app.schemas.research import ResearchRequest, ResearchResponse
from uuid import uuid4
from fastapi import Request
logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/agent",
    tags=["Research Agent"],
)

@router.post("/research", response_model=ResearchResponse)
async def run_research_agent(
    data: ResearchRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if data.project_id and data.conversation_id:
        raise HTTPException(
            400, 
            "Choose either a project or a conversation.",
        )
    
    if data.project_id:
        result = await db.execute(
            select(
                Project.id
            ).where(
                Project.id == data.project_id,
                Project.owner_id == current_user.id
            )
        )
        
        if result.scalar_one_or_none() is None:
            raise HTTPException(404, "Project not found .")
        
    if data.conversation_id:
        result = await db.execute(
            select(
                Conversation
            ).where(
                Conversation.id == data.conversation_id,
                Conversation.owner_id == current_user.id,
            )
        )
        
        conversation = result.scalar_one_or_none()
        if conversation is None:
            raise HTTPException(404, "Conversation not found.")
        
    try:
        graph = request.app.state.research_graph

        if data.conversation_id:
            thread_id = (
                f"user:{current_user.id}:"
                f"conversation:{data.conversation_id}"
            )
        else:
            thread_id = f"user:{current_user.id}:research:{uuid4()}"
            
        result = await graph.ainvoke({
            "question": data.question,
            "owner_id": current_user.id,
            "project_id": data.project_id,
            "conversation_id": data.conversation_id,
            "source_mode": data.source_mode
        }, config={
            "configurable": {
                "thread_id": thread_id
            }
        })
        
        return ResearchResponse(
            question=data.question,
            source_mode=result.get("source_mode", data.source_mode),
            answer=result.get("answer",""),
            citations=result.get("citations", []),
        )
    
    except Exception:
        logger.exception("Research agent execution failed")
        
        raise HTTPException(
            status_code=502,
            detail="The research agent could not complete the request."
        )
