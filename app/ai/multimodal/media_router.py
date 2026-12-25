from pathlib import Path

from app.ai.multimodal.image_processor import analyze_image
from app.ai.multimodal.video_processor import analyze_video


IMAGE_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/gif",
}

VIDEO_TYPES = {
    "video/mp4",
    "video/mpeg",
    "video/quicktime",
    "video/webm",
}

async def process_media(
    file_path: str | None,
    mime_type: str,
    prompt: str,
):
    file_path = Path(file_path)
    
    if not file_path.is_file():
        raise FileNotFoundError("Media file not Found")
    
    if mime_type in IMAGE_TYPES:
        return await analyze_image(
            image_path=file_path,
            mime_type=mime_type,
             prompt=prompt
        )
    
    if mime_type in VIDEO_TYPES:
        return await analyze_video(
            video_path=file_path,
            prompt=prompt
        )
    raise ValueError(f"Unsupported media type: {mime_type}")
