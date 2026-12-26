import base64
from pathlib import Path

from langchain_core.messages import HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from app.core.config import settings
from app.ai.llm.content import extract_text_content

def get_visoin_model():
    return ChatGoogleGenerativeAI(
        model=settings.GEMINI_MODEL,
        google_api_key=settings.GEMINI_API_KEY,
        temperature=settings.GEMINI_TEMPERATURE,
        max_output_tokens=settings.GEMINI_MAX_OUTPUT_TOKENS,
    )
async def analyze_image(
    image_path: str | Path,
    mime_type: str,
    prompt: str,
) -> str:
    image_path = Path(image_path)
    
    if not image_path.is_file():
        raise FileExistsError("Image file not found")
    
    allowed_types = {
        "image/jpeg",
        "image/png",
        "image/webp",
        "image/gif",
    }
    
    if mime_type not in allowed_types:
         raise ValueError("Unsupported image format")
    image_data = image_path.read_bytes()
    encoded_image = base64.b64encode(image_data).decode("utf-8")
    
    model = get_visoin_model()
    
    message = HumanMessage(
        content=[
             {
                "type": "text",
                "text": prompt,
            },
            {
                "type": "image",
                "base64": encoded_image,
                "mime_type": mime_type,
            },
        ]
    )
    
    response = await model.ainvoke([message])
    
    return extract_text_content(response.content)
