
import asyncio
from pathlib import Path

from google import genai
from google.genai import types

from app.core.config import settings


client = genai.Client(api_key=settings.GEMINI_API_KEY)


async def analyze_video(
    video_path: str | Path,
    prompt: str,
) -> str:
    video_path = Path(video_path)

    if not video_path.is_file():
        raise FileNotFoundError("Video file not found")

    uploaded_file = None

    try:
        uploaded_file = await asyncio.to_thread(
            client.files.upload,
            file=str(video_path),
        )

        # Wait for Gemini to finish processing.
        while uploaded_file.state == types.FileState.PROCESSING:
            await asyncio.sleep(2)

            uploaded_file = await asyncio.to_thread(
                client.files.get,
                name=uploaded_file.name,
            )

        if uploaded_file.state == types.FileState.FAILED:
            raise RuntimeError("Gemini video processing failed")

        response = await asyncio.to_thread(
            client.models.generate_content,
            model=settings.GEMINI_MODEL,
            contents=[
                types.Part.from_uri(
                    file_uri=uploaded_file.uri,
                    mime_type=uploaded_file.mime_type,
                ),
                prompt,
            ],
        )

        return response.text or "No video analysis was generated."

    finally:
        if uploaded_file is not None:
            try:
                await asyncio.to_thread(
                    client.files.delete,
                    name=uploaded_file.name,
                )
            except Exception:
                # Log cleanup failures in production.
                pass
