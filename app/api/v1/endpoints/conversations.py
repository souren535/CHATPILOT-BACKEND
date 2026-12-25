from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.conversation import (
    ConversationCreate,
    ConversationResponse,
    ConversationUpdate,
)
from app.schemas.message import MessageCreate, MessageResponse
from app.services import conversation_service, message_service


router = APIRouter(prefix="/conversations", tags=["Conversations"])

@router.post(
    "",
    response_model = ConversationResponse,
    status_code=status.HTTP_201_CREATED,
)

async def create_conversation_endpoint(data: ConversationCreate, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    
    try:
        conversation = await conversation_service.create_conversation(db, current_user, data)
        return conversation
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    
@router.get("", response_model=list[ConversationResponse])
async def list_conversations_endpoint(project_id: UUID | None = None, search: str | None = None, limit: int = 50, offset: int = 0, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    conversations = await conversation_service.get_user_conversations(db, current_user, project_id, search, limit, offset)
    return conversations

@router.get("/{conversation_id}", response_model=ConversationResponse)
async def get_conversation_endpoint(conversation_id: UUID, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    
    conversation = await conversation_service.get_conversation_by_id(db, current_user, conversation_id)
    
    if conversation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    
    return conversation


@router.patch("/{conversation_id}", response_model=ConversationResponse, status_code=status.HTTP_200_OK)
async def update_conversation_endpoint(conversation_id: UUID, data: ConversationUpdate, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    
    conversation = await conversation_service.get_conversation_by_id(db, current_user, conversation_id)
    
    if conversation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    
    return await conversation_service.update_conversation(db, conversation, data)


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation_endpoint(conversation_id: UUID, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    
    conversation = await conversation_service.get_conversation_by_id(db, current_user, conversation_id)
    
    if conversation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    
    await conversation_service.delete_conversation(db, conversation)
    return None

@router.post("/{conversation_id}/messages", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
async def create_message_endpoint(conversation_id: UUID, data: MessageCreate, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    
    conversation = await conversation_service.get_conversation_by_id(db, current_user, conversation_id)
    
    if conversation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    
    try:
        message = await message_service.create_user_message(
            db, current_user, data, conversation_id
        )
        return message
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    

@router.get("/{conversation_id}/messages", response_model=list[MessageResponse], status_code=status.HTTP_200_OK)

async def list_messages_endpoint(conversation_id: UUID, limit: int = Query(default=50, ge=1, le=100), offset: int = Query(default=0, ge=0), db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    try:
        return await message_service.get_conversation_messages(db, current_user, conversation_id, limit, offset)
    
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
