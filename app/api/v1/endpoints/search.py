from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.search import (
    DocumentSearchRequest,
    DocumentSearchResponse,
)
from app.ai.rag.retriever import retrieve_relevant_chunks

router = APIRouter(prefix="/search", tags=["Semantic Search"])

@router.post("/documents", response_model=DocumentSearchResponse)
async def search_documents(
    data: DocumentSearchResponse,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user), 
):
    
    result = await retrieve_relevant_chunks(
        db=db,
        owner_id=current_user.id,
        query=data.query,
        project_id = data.projct_id,
        conversation_id=data.conversation_id,
        top_k=data.top_k,
    )
    
    return {
        "query": data.query,
        "total_result": len(result),
        "result": result
    }