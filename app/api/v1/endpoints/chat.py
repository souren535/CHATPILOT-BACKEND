import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.chat_service import send_chat_message
from fastapi.responses import StreamingResponse
from app.services.streaming_service import (
    prepare_streaming_chat,
    stream_gemini_response,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix = "/chat",
    tags=["AI Chat"],
)

@router.post("", response_model=ChatResponse)
async def chat_endpoint(
    data: ChatRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    
):
    
    try:
        if data.edit_message_id is not None:
            raise HTTPException(
                status_code=400,
                detail="Message edits must be sent through /chat/stream.",
            )
        conversation, assistant_message = await send_chat_message(
            db=db,
            current_user=current_user,
            data=data,
        )
        
        return ChatResponse(
            conversation_id=conversation.id,
            message_id=assistant_message.id,
            role=assistant_message.role,
            content=assistant_message.content,
            created_at=assistant_message.created_at,
            conversation_title=conversation.title,
            citations=(assistant_message.metadata_json or {}).get("citations", []),
        )
    
    except ValueError as e:
        raise HTTPException(
            status_code=404,
            detail=str(e),
        )
    
    except Exception:
        logger.exception("Chat request failed")
        
        raise HTTPException(
            status_code=502,
            detail="AI service could not complete your request. ",
        )


@router.post("/stream")
async def stream_chat_endpoint(data: ChatRequest, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    
    try:
        conversation_id, user_message_id, conversation_title, prompt_messages, citations = await prepare_streaming_chat(
            db=db,
            current_user=current_user,
            data=data
        )
        
    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        )
    except Exception:
        logger.exception("Could not prepare streaming chat")
        
        raise HTTPException(
            status_code=500,
            detail="Could not prepare your chat request.",
        )
    
    return StreamingResponse(
        stream_gemini_response(
            conversation_id=conversation_id,
            owner_id=current_user.id,
            prompt_message=prompt_messages,
            citations=citations,
            enable_mcp=data.enable_mcp,
            enable_web_search=data.enable_web_search,
            user_message_id=user_message_id,
            conversation_title=conversation_title,
        ),
        media_type= "text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        }
    )
