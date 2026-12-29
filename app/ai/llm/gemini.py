from functools import lru_cache

from langchain_google_genai import ChatGoogleGenerativeAI

from app.core.config import settings


@lru_cache
def get_gemini_model() -> ChatGoogleGenerativeAI:
    return ChatGoogleGenerativeAI(
        model=settings.GEMINI_MODEL,
        api_key=settings.GEMINI_API_KEY,
        temperature=settings.GEMINI_TEMPERATURE,
        max_output_tokens=settings.GEMINI_MAX_OUTPUT_TOKENS,
        max_retries=2,
        timeout=60,
    )


@lru_cache
def get_stream_model():
    backup = ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite",
        api_key=settings.GEMINI_API_KEY,
        max_output_tokens=settings.GEMINI_MAX_OUTPUT_TOKENS,
        max_retries=2,
        timeout=60,
    )
    return get_gemini_model().with_fallbacks([backup])
