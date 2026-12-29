from datetime import datetime, timezone
from uuid import UUID

from langchain_core.messages import AIMessage, HumanMessage
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.rag.retriever import retrieve_relevant_chunks
from app.ai.rag.prompts import rag_prompt
from app.ai.rag.citations import build_rag_context
from app.ai.rag.citation_validator import validate_citation_labels

from app.ai.multimodal.image_loader import load_chat_images
from app.ai.multimodal.video_loader import load_chat_videos
from app.ai.multimodal.media_context import build_media_context

from app.ai.agents.mcp_graph import build_mcp_graph

from app.models.conversation import Conversation
from app.models.message import Message
from app.models.project import Project
from app.models.user import User
from app.ai.llm.chat_model import get_chat_model
from app.schemas.chat import ChatRequest
from app.ai.agents.mcp_metadata import extract_mcp_metadata
from app.services.conversation_service import title_from_first_message
from app.ai.llm.content import extract_text_content
from langchain_core.output_parsers import StrOutputParser

async def send_chat_message(
   
     db: AsyncSession,
     current_user: User,
     data: ChatRequest,    
) -> tuple[Conversation, Message]:
    
     if not data.content.strip():
         raise ValueError("Message cannot be empty.")
    
     if data.conversation_id is not None:
         
        result = await db.execute(
                 select(Conversation).where(
                     Conversation.id == data.conversation_id,
                     Conversation.owner_id == current_user.id,
                 )
        )
    
        conversation = result.scalar_one_or_none()
    
        if conversation is None:
           raise ValueError("Conversation not found or access denied.")
       
        if data.project_id is not None and data.project_id != conversation.project_id:
            raise ValueError("Conversation does not belong to this project.")
    
     else:
         if data.project_id is not None:
            result = await db.execute(
                select(Project).where(
                    Project.id == data.project_id,
                    Project.owner_id == current_user.id,
                )
            ) 
            
            if result.scalar_one_or_none() is None:
                raise ValueError("Project not found or access denied.")
            
         conversation = Conversation(
                owner_id=current_user.id,
                project_id=data.project_id,
                title=title_from_first_message(data.content),
            )
         db.add(conversation)
         await db.flush()
         
     try:
        if conversation.title == "New Chat":
            first_message_result = await db.execute(
                select(Message.id)
                .where(
                    Message.conversation_id == conversation.id,
                    Message.role == "user",
                )
                .limit(1)
            )
            if first_message_result.scalar_one_or_none() is None:
                conversation.title = title_from_first_message(data.content)

        images = await load_chat_images(
            db=db,
            owner_id=current_user.id,
            image_document_ids=data.image_document_ids,
            conversation_id=conversation.id,
        )
        videos = await load_chat_videos(
            db=db,
            owner_id=current_user.id,
            video_document_ids=data.video_document_ids,
            conversation_id=conversation.id,
        )

        attachments = [
            {
                "document_id": image["document_id"],
                "filename": image["filename"],
                "file_path": image["path"],
                "mime_type": image["mime_type"],
            }
            for image in images
        ]
        attachments.extend(
            {
                "document_id": video["document_id"],
                "filename": video["filename"],
                "file_path": video["path"],
                "mime_type": video["mime_type"],
            }
            for video in videos
        )

        media_context = await build_media_context(
            attachments=attachments,
            prompt=data.content.strip(),
        )
        final_prompt = data.content.strip()
        if media_context:
            final_prompt += (
                "\n\nAttached media analysis:\n" + media_context
            )

        attachment_metadata = [
            {
                "document_id": str(attachment["document_id"]),
                "filename": attachment["filename"],
                "mime_type": attachment["mime_type"],
            }
            for attachment in attachments
        ]

        user_message = Message(
            conversation_id = conversation.id,
            role = "user",
            content = data.content.strip(),
            metadata_json={"attachments": attachment_metadata},
        )
    
        db.add(user_message)
    
        conversation.updated_at = datetime.now(timezone.utc)
        await db.commit()
        await db.refresh(conversation)
        
        retrieved_chunks = await retrieve_relevant_chunks(
            db=db,
            owner_id=current_user.id,
            query=final_prompt,
            project_id=conversation.project_id,
            conversation_id=conversation.id,
            top_k=5,
        )
        
        context, citations = build_rag_context(retrieved_chunks)
        
        history_result = await db.execute(
         select(Message)
         .where(Message.conversation_id == conversation.id, Message.id != user_message.id).order_by(Message.created_at.asc(), Message.id.asc())
         .order_by(Message.created_at.asc(), Message.id.asc())
        )
        stored_messages = history_result.scalars().all()
    
        chat_history = []
        for message in stored_messages:
          if message.role == "user":
             chat_history.append(
                 HumanMessage(content=message.content)
             )
        
          elif message.role == 'assistant':
            chat_history.append(
                AIMessage(content=message.content)
            )
        prompt_context = (
            context if context else (
                "No relevant document passages were retrieved. "
                "Do not invent document evidence or citations."
            )
        )

        project_instructions = None
        if conversation.project_id is not None:
            project_instructions = await db.scalar(
                select(Project.instructions).where(
                    Project.id == conversation.project_id,
                    Project.owner_id == current_user.id,
                )
            )

        prompt_messages = rag_prompt.format_messages(
            context=prompt_context,
            chat_history=chat_history,
            project_instructions=project_instructions or "No project-specific instructions.",
        )
        prompt_messages.append(HumanMessage(content=final_prompt))
        mcp_tool_metadata = []
        if data.enable_mcp:
            mcp_graph = await build_mcp_graph(
                owner_id=current_user.id
            )
        
            result = await mcp_graph.ainvoke(
                {
                    "messages": prompt_messages,
                },
                config={
                    "recursion_limit": 10,
                }
            )
            final_messages = result.get("messages", [])
            mcp_tool_metadata = extract_mcp_metadata(final_messages)
            assistant_response = None
        
            for message in reversed(final_messages):
                if isinstance(message, AIMessage) and not message.tool_calls:
                    assistant_response = message
                    break
            if assistant_response is None:
                raise RuntimeError(
                    "The MCP agent did not return a final response."
                )
            assistant_content = assistant_response.content
        else:
            model = get_chat_model()
            assistant_content = await (model | StrOutputParser()).ainvoke(
                prompt_messages
            )
            
        assistant_content = extract_text_content(assistant_content)
        if not assistant_content.strip():
            raise RuntimeError("The AI model returned no readable text.")

        citations = validate_citation_labels(assistant_content, citations)
            
        assistant_message = Message(
            conversation_id = conversation.id, 
            role='assistant', 
            content=assistant_content, 
            metadata_json={
                "citations": citations,
                "mcp_tools": mcp_tool_metadata,
            },
        )
        
        db.add(assistant_message)
        conversation.updated_at = datetime.now(timezone.utc)
        
        await db.commit()
        await db.refresh(assistant_message)
        
        return conversation, assistant_message
     except Exception:
         await db.rollback()
         raise
