from functools import lru_cache

from langchain_google_genai import GoogleGenerativeAIEmbeddings

from app.core.config import settings

@lru_cache
def get_embedding_model():
    return GoogleGenerativeAIEmbeddings(
        model=settings.EMBEDDING_MODEL,
        google_api_key=settings.GEMINI_API_KEY,
        output_dimensionality=settings.EMBEDDING_DIMENSIONS,
        task_type="RETRIEVAL_DOCUMENT",
    )

@lru_cache 
def get_query_embedding_model():
    return GoogleGenerativeAIEmbeddings(
        model=settings.EMBEDDING_MODEL,
        google_api_key=settings.GEMINI_API_KEY,
        output_dimensionality=settings.EMBEDDING_DIMENSIONS,
        task_type="RETRIEVAL_QUERY",
    )
async def embed_documents(texts: list[str]) -> list[list[float]]:
    model = get_embedding_model()
    return await model.aembed_documents(texts)

async def embed_query(text: str) -> list[float]:
    model = get_embedding_model()
    return await model.aembed_query(text)
