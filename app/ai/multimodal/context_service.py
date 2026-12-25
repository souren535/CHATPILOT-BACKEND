from app.ai.rag.retriever import retrieve_relevant_chunks
from app.ai.rag.citations import build_rag_context

from app.ai.multimodal.image_loader import load_chat_images
from app.ai.multimodal.video_loader import load_chat_videos
from app.ai.multimodal.video_service import analyze_video


async def build_multimodal_context(
    
    db,
    owner_id,
    conversation_id,
    question,
    image_document_ids=None,
    video_document_ids=None,
):
    image_document_ids = image_document_ids or []
    video_document_ids = video_document_ids or []
    
    retrieved_chunks = await retrieve_relevant_chunks(
        db=db,
        owner_id=owner_id,
        query=question,
        conversation_id=conversation_id,
        top_k=5,
    ) 
    
    document_context, citations = build_rag_context(
        retrieved_chunks
    )
    
    images = await load_chat_images(
        db=db,
        owner_id=owner_id,
        image_document_ids=image_document_ids,
        conversation_id=conversation_id
    )
    
    videos = await load_chat_videos(
        db=db,
        owner_id=owner_id,
        video_document_ids=video_document_ids,
        conversation_id=conversation_id,
    )
    
    video_context_parts = []
    
    for video in videos:
        analysis = await analyze_video(
            video_path=video["path"],
            mime_type=video["mime_type"],
            question=(
                "Summarize the video, identify important events, "
                "and include relevant timestamps."
            ),
        )
        
        video_context_parts.append(
            f"video: {video['filename']}\n{analysis}"
        )
        
    video_context = "\n\n".join(video_context_parts)
    
    return {
        "document_context": document_context,
        "citations": citations,
        "images": images,
        "video_context": video_context,
    }