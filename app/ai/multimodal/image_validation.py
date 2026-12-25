from fastapi import HTTPException, UploadFile


ALLOWED_IMAGE_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
}

MAX_IMAGE_SIZE = 10 * 1024 * 1024

async def validate_image(file: UploadFile) -> bytes:
    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=415,
            detail="Unsupported image format .",
        )
    
    image_bytes = await file.read(MAX_IMAGE_SIZE +1)
    
    if not image_bytes:
        raise HTTPException(
            status_code=400,
            detail="Uploaded image is empty. ",
        )
    
    if len(image_bytes) > MAX_IMAGE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="Image exceeds the 10 MB size limit."
        )
        
    signature = {
        "image/jpeg": (b"\xff\xd8\xff",),
        "image/png": (b"\x89PNG\r\n\x1a\n",),
        "image/webp": (b"RIFF",),
    }
    
    expected_signatures = signature[file.content_type]
    
    if not any(
        image_bytes.startswith(signature)
        for signature in expected_signatures
    ):
        raise HTTPException(
            status_code=400,
            detail="Image content does not mathch its declared format .",
        )
    
    if file.content_type == "image/webp":
        if image_bytes[8:12] != b"WEBP":
            raise HTTPException(
                status_code=400,
                detail="Invalid WEBP image.",
            )
    await file.seek(0)
    return image_bytes