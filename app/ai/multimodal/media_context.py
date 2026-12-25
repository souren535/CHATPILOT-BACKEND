
from pathlib import Path

from app.ai.multimodal.media_router import process_media


async def build_media_context(
    attachments: list[dict],
    prompt: str,
) -> str:
    if not attachments:
        return ""

    results = []

    for index, attachment in enumerate(attachments, start=1):
        file_path = Path(attachment["file_path"])
        mime_type = attachment["mime_type"]

        analysis = await process_media(
            file_path=file_path,
            mime_type=mime_type,
            prompt=prompt or "Describe and analyze this media.",
        )

        results.append(
            f"[Media {index}: {mime_type}]\n{analysis}"
        )

    return "\n\n".join(results)
