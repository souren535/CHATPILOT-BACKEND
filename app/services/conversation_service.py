from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation
from app.models.project import Project
from app.models.user import User
from app.schemas.conversation import (
    ConversationCreate,
    ConversationUpdate,
)


def title_from_first_message(content: str) -> str:
    """Create a concise conversation title from the first user message."""
    normalized = " ".join(content.split())
    if len(normalized) <= 60:
        return normalized
    return normalized[:57].rstrip() + "..."


async def create_conversation(
    
db: AsyncSession, current_user: User, data: ConversationCreate
) -> Conversation:
    
    if data.project_id is not None:
        
        result = await db.execute(
            select(Project).where(Project.id == data.project_id, Project.owner_id == current_user.id)
        )
        
        project = result.scalar_one_or_none()
        
        if project is None:
            raise ValueError("Project not found or does not belong to the user.")
        
    conversation = Conversation(
        owner_id=current_user.id,
        project_id=data.project_id,
        title=data.title.strip(),
    )
    
    db.add(conversation)
    await db.commit()
    await db.refresh(conversation)
    return conversation


async def get_user_conversations(db: AsyncSession, current_user: User, project_id: UUID | None = None, search: str | None = None, limit: int = 50, offset: int = 0 ) -> list[Conversation]:
    
     query = select(Conversation).where(Conversation.owner_id == current_user.id)
     
     if project_id is not None:
            query = query.where(Conversation.project_id == project_id)
            
     if search:
         query = query.where(Conversation.title.ilike(f"%{search}%"))
         
     query = (
         query.order_by(Conversation.updated_at.desc(),Conversation.id.desc()
     ).limit(limit).offset(offset))
            
     result = await db.execute(query)
     
     return list(result.scalars().all())
 

async def get_conversation_by_id(
    db: AsyncSession, current_user: User, conversation_id: UUID
) -> Conversation | None:
    
      result = await db.execute(
          select(Conversation).where(
                Conversation.id == conversation_id, Conversation.owner_id == current_user.id
          )
      )
      
      return result.scalar_one_or_none()
  

async def update_conversation(
    db: AsyncSession, conversation: Conversation, data: ConversationUpdate
) -> Conversation: 
    
    conversation.title = data.title.strip()
    
    await db.commit()
    await db.refresh(conversation)

    return conversation


async def delete_conversation(db: AsyncSession, conversation: Conversation) -> None:
    await db.delete(conversation)
    await db.commit()
