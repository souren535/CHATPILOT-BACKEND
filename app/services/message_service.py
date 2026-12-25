
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation
from app.models.message import Message
from app.models.user import User
from app.schemas.message import MessageCreate



async def create_user_message(
    db: AsyncSession, current_user: User, data: MessageCreate, conversation_id: UUID
) -> Message:
    
       result = await db.execute(
           select(Conversation).where(
               Conversation.id == conversation_id,
               Conversation.owner_id == current_user.id,
           )
     )
       
       conversation = result.scalar_one_or_none()
       
       if conversation is None:
              raise ValueError("Conversation not found or does not belong to the user.")
        
       message = Message(
           conversation_id=conversation_id,
           role="user",
           content=data.content.strip(),
       )
       conversation.updated_at = datetime.now(timezone.utc)
       db.add(message)
       await db.commit()
       await db.refresh(message)
       return message
   
async def get_conversation_messages(
    db: AsyncSession, 
    current_user: User,
    conversation_id: UUID,
    limit: int = 50,
    offset: int = 0
    
    ) -> list[Message]:
    
       result = await db.execute(
           
            select(Conversation).where(Conversation.id == conversation_id, Conversation.owner_id == current_user.id, )
        )
       
       conversation = result.scalar_one_or_none()
       
       if conversation is None:
              raise ValueError("Conversation not found or does not belong to the user.")
          
       messages_result = await db.execute(
            select(Message).where(Message.conversation_id == conversation_id).order_by(Message.created_at.asc(), Message.id.asc()).limit(limit).offset(offset)
       )
       
       return list(messages_result.scalars().all())

   