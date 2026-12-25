
from fastapi import HTTPException, UploadFile

from app.core.config import settings

ALLOWED_VIDEO_TYPES = {
    "video/mp4",
    "video/quicktime",
    "video/webm",
}


async def validate_video(file: UploadFile) -> bytes:
    if file.content_type not in ALLOWED_VIDEO_TYPES:
        raise HTTPException(
            status_code=415,
            detail="Unsupported video format.",
        )
    max_size = (
        settings.MAX_VIDEO_UPLOAD_SIZE_MB * 1024 * 1024
    )
    
    video_bytes = await file.read(max_size + 1)
    if not video_bytes:
        raise HTTPException(
            status_code=400,
            detail="Uploaded video is empty.",
        )
    
    if len(video_bytes) > max_size:
        raise HTTPException(
            status_code=413,
            detail="Video exceeds the maximum upload size.",
        )
        
    if file.content_type in {
        "video/mp4",
        "video/quicktime",
    }:
        if len(video_bytes) < 12 or video_bytes[4:8] != b"ftyp":
            raise HTTPException(
                status_code=400,
                detail="Invalid MP4/MOV video file.",
            )
    
    elif file.content_type == "video/webm":
        if not video_bytes.startswith(b"\x1a\x45\xdf\xa3"):
              raise HTTPException(
                status_code=400,
                detail="Invalid WEBM video file.",
            )
    
    await file.seek(0)
    return video_bytes