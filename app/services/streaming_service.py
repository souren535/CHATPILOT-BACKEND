import json
import logging
from datetime import datetime, timezone
from typing import AsyncGenerator
from uuid import UUID
from base64 import b64encode

from langchain_core.messages import AIMessage, HumanMessage
from sqlalchemy import delete, select

from app.ai.llm.gemini import get_stream_model
from app.ai.llm.web_search import stream_with_search
from app.ai.llm.content import extract_text_content
from app.ai.llm.content import normalize_model_text
from langchain_core.output_parsers import StrOutputParser
from app.ai.rag.prompts import rag_prompt
from app.database.session import AsyncSessionLocal
from app.models.conversation import Conversation
from app.models.message import Message
from app.models.project import Project
from app.models.user import User
from app.schemas.chat import ChatRequest
from app.ai.rag.retriever import retrieve_relevant_chunks
from app.ai.rag.citations import build_rag_context
from app.ai.rag.citation_validator import validate_citation_labels
from app.ai.multimodal.image_loader import load_chat_images
from app.ai.agents.mcp_graph import build_mcp_graph
from app.ai.agents.mcp_metadata import extract_mcp_metadata
from app.services.conversation_service import title_from_first_message

logger = logging.getLogger(__name__)

def see_event(event: str, data: dict) -> str:
    """Format one Server-Sent Event."""
    
    return (
        f"event: {event}\n"
        f"data: {json.dumps(data, ensure_ascii=False)}\n\n"
    )
    
def extract_text(content) -> str:
    """Compatibility wrapper for extracting readable model response text."""
    return extract_text_content(content)

async def prepare_streaming_chat(db, current_user: User, data: ChatRequest,):
    
    """ Validate/create the conversation, save the user message,
    and prepare the LangChain prompt before the HTTP stream starts."""
    
    if not data.content.strip():
        raise ValueError("Message cannot be empty.")
    
    if data.edit_message_id is not None and data.conversation_id is None:
        raise ValueError("conversation_id is required when editing a message.")

    if data.conversation_id:
        result = await db.execute(
            select(Conversation).where(
                Conversation.id == data.conversation_id,
                Conversation.owner_id == current_user.id,
            )
        )
        conversation = result.scalar_one_or_none()
        
        if conversation is None:
            raise ValueError("Conversation not found.")
        
        if (data.project_id is not None and data.project_id != conversation.project_id):
            raise ValueError("Conversation does not belong to this project. ")
    
    else:
        if data.project_id is not None:
            result = await db.execute(
                select(Project).where(
                    Project.id == data.project_id,
                    Project.owner_id == current_user.id,
                )
            )
            
            if result.scalar_one_or_none() is None:
                raise ValueError("Project not Found.")
        
        conversation = Conversation(
            owner_id = current_user.id,
            project_id = data.project_id,
            title = title_from_first_message(data.content),
        )
        db.add(conversation)
        await db.flush()
    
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
        
    if data.edit_message_id is not None:
        user_message_result = await db.execute(
            select(Message).where(
                Message.id == data.edit_message_id,
                Message.conversation_id == conversation.id,
                Message.role == "user",
            )
        )
        user_message = user_message_result.scalar_one_or_none()
        if user_message is None:
            raise ValueError("User message not found in this conversation.")

        ordered_result = await db.execute(
            select(Message.id)
            .where(
                Message.conversation_id == conversation.id,
                Message.created_at >= user_message.created_at,
            )
            .order_by(Message.created_at.asc(), Message.id.asc())
        )
        ordered_ids = list(ordered_result.scalars().all())
        following_ids = ordered_ids[ordered_ids.index(user_message.id) + 1:]
        if following_ids:
            await db.execute(
                delete(Message).where(Message.id.in_(following_ids))
            )
        user_message.content = data.content.strip()
        user_message.metadata_json = None
    else:
        user_message = Message(
            conversation_id=conversation.id,
            role="user",
            content=data.content.strip(),
        )
        db.add(user_message)

    conversation.updated_at = datetime.now(timezone.utc)
    
    await db.commit()
    await db.refresh(conversation)
    
    retrieved_chunks = await retrieve_relevant_chunks(
        db=db,
        owner_id=current_user.id,
        query=data.content.strip(),
        project_id=conversation.project_id,
        conversation_id=conversation.id,
        top_k=5,
    )
    
    context, citations = build_rag_context(retrieved_chunks)
    
    history_result = await db.execute(
        
        select(Message)
        .where(
            Message.conversation_id == conversation.id,
            Message.id != user_message.id,
        )
        .order_by(Message.created_at.asc(), Message.id.asc())
    )
    
    stored_messages = history_result.scalars().all()
    
    chat_history = []
    
    for message in stored_messages:
        if message.role == "user":
             chat_history.append(HumanMessage(content=message.content))
        elif message.role == "assistant":
            chat_history.append(AIMessage(content=message.content))
    
    project_instructions = None
    if conversation.project_id is not None:
        project_instructions = await db.scalar(
            select(Project.instructions).where(
                Project.id == conversation.project_id,
                Project.owner_id == current_user.id,
            )
        )

    prompt_messages = rag_prompt.format_messages(
        context = context or "No relevant document passages were found. ",
        chat_history = chat_history,
        project_instructions=project_instructions or "No project-specific instructions.",
    )
    
    user_content = [
        {
            "type": "text",
            "text": data.content.strip()
        }
    ]
    for image in images:
        user_content.append({
            "type": "image",
            "base64": b64encode(image["bytes"]).decode("utf-8"),
            "mime_type": image["mime_type"],
        })
    
    current_user_message = HumanMessage(content=user_content)
    prompt_messages.append(current_user_message)
    
    return conversation.id, user_message.id, conversation.title, prompt_messages, citations

async def save_assistant_message(
    conversation_id: UUID,
    owner_id: UUID,
    content: str,
    citations: list[dict],
    mcp_tools: list[dict] | None = None,
) -> UUID:
    """Save the completed response useing a seperate DB session."""
    
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.owner_id == owner_id,
            )
        )
        conversation = result.scalar_one_or_none()
        
        if conversation is None:
            raise ValueError("Conversation not Found .")
        
        message = Message(
            conversation_id = conversation_id,
            role = "assistant",
            content=content,
            metadata_json={"citations": citations, "mcp_tools": mcp_tools or []},
        )
        
        db.add(message)
        conversation.updated_at = datetime.now(timezone.utc)
        
        await db.commit()
        await db.refresh(message)
        
        return message.id
    
async def stream_gemini_response(
    conversation_id: UUID,
    owner_id: UUID,
    prompt_message: list,
    citations: list[dict],
    enable_mcp: bool = False,
    enable_web_search: bool = False,
    user_message_id: UUID | None = None,
    conversation_title: str | None = None,
) -> AsyncGenerator[str, None]:
    """Stream a chat response and persist the completed assistant message."""
    
    full_response = ""
    raw_response = ""
    mcp_tools: list[dict] = []
    
    try:
        yield see_event(
            "start",
            {
                "conversation_id": str(conversation_id),
                "title": conversation_title,
                "user_message_id": str(user_message_id) if user_message_id else None,
            },
        )

        if enable_mcp:
            graph = await build_mcp_graph(owner_id=owner_id)
            result = await graph.ainvoke(
                {"messages": prompt_message},
                config={"recursion_limit": 10},
            )
            messages = result.get("messages", [])
            mcp_tools = extract_mcp_metadata(messages)
            assistant_message = next(
                (
                    message for message in reversed(messages)
                    if isinstance(message, AIMessage) and not message.tool_calls
                ),
                None,
            )
            if assistant_message is None:
                raise RuntimeError("The MCP agent did not return a final response.")
            full_response = extract_text(assistant_message.content)
            yield see_event(
                "token",
                {
                    "conversation_id": str(conversation_id),
                    "content": full_response,
                },
            )
        elif enable_web_search:
            async for kind, value in stream_with_search(get_stream_model(), prompt_message):
                if kind == "search":
                    yield see_event("search", {"active": value})
                else:
                    raw_response += value
                    yield see_event("token", {"conversation_id": str(conversation_id), "content": value})
            full_response = normalize_model_text(raw_response)
        else:
            model = get_stream_model()
            chain = model | StrOutputParser()
            async for text in chain.astream(prompt_message):
                if not text:
                    continue
                raw_response += text
                yield see_event(
                    "token",
                    {
                        "conversation_id": str(conversation_id),
                        "content": normalize_model_text(text),
                    },
                )
            full_response = normalize_model_text(raw_response)
        if not full_response:
            raise RuntimeError("Gemini returned an empty response .")

        citations = validate_citation_labels(full_response, citations)
        
        assistant_message_id = await save_assistant_message(
            conversation_id=conversation_id,
            owner_id= owner_id,
            content= full_response,
            citations=citations,
            mcp_tools=mcp_tools,
        )
        
        yield see_event(
            "done",
            {
                "conversation_id": str(conversation_id),
                "message_id": str(assistant_message_id),
                "content": full_response,
                "citations": citations,
            },
        )
        
    except Exception as exc:
        logger.exception("Gemini streaming failed")

        if type(exc).__name__ == "GoogleRateLimitError":
            user_message = (
                "The AI service has reached its current usage limit. "
                "Please try again later, after the quota resets. "
                "Your submitted message is saved; you can retry or edit it."
            )
        else:
            user_message = (
                "The AI service could not complete your response. "
                "Your submitted message is saved; you can retry or edit it."
            )
        
        yield see_event(
            "error",
            {
                "message": user_message,
                "conversation_id": str(conversation_id),
                "user_message_id": str(user_message_id) if user_message_id else None,
                "error_type": type(exc).__name__,
                "retryable": True,
            }
        )
