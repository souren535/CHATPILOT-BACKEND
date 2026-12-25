import asyncio
import logging

from google import genai

from app.core.config import settings


logger = logging.getLogger(__name__)


def get_video_client():
    return genai.Client(api_key=settings.GEMINI_API_KEY)


async def analyze_video(
    video_path: str,
    mime_type: str,
    question: str,
) -> str:
    client = get_video_client()
    uploaded_file = None

    try:
        logger.info("Uploading video to Gemini for temporary processing")
        try:
            uploaded_file = await asyncio.to_thread(
                client.files.upload,
                file=video_path,
                config={"mime_type": mime_type},
            )
        except Exception:
            logger.exception("Gemini video upload failed")
            raise

        try:
            async with asyncio.timeout(
                settings.VIDEO_PROCESSING_TIMEOUT_SECONDS
            ):
                while uploaded_file.state.name == "PROCESSING":
                    await asyncio.sleep(5)
                    uploaded_file = await asyncio.to_thread(
                        client.files.get,
                        name=uploaded_file.name,
                    )

                if uploaded_file.state.name != "ACTIVE":
                    raise RuntimeError(
                        "Gemini could not process the uploaded video."
                    )
        except Exception:
            logger.exception("Gemini video processing failed or timed out")
            raise

        try:
            response = await asyncio.to_thread(
                client.models.generate_content,
                model=settings.GEMINI_MODEL,
                contents=[uploaded_file, question],
            )
        except Exception:
            logger.exception("Gemini video response generation failed")
            raise

        return response.text or "No response generated."

    finally:
        if uploaded_file is not None:
            try:
                await asyncio.to_thread(
                    client.files.delete,
                    name=uploaded_file.name,
                )
            except Exception:
                logger.exception("Gemini temporary video cleanup failed")

        try:
            await asyncio.to_thread(client.close)
        except Exception:
            logger.exception("Gemini video client cleanup failed")
