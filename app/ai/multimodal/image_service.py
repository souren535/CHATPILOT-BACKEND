from langchain_core.messages import HumanMessage
from app.ai.llm.gemini import get_gemini_model
from app.ai.llm.content import extract_text_content

async def analyze_image(image_bytes: bytes, mime_type:str, question: str) -> str:
    
    if not image_bytes:
        raise ValueError(
            "Image data cannot be empty ."
        )
    
    if mime_type not in {
        "image/jpeg",
        "image/png",
        "image/webp",
    }:
        raise ValueError("Unsupported image MIME type.")
    
    if not question.strip():
        question = "Describe this image in detail."
        
    message = HumanMessage(
        content=[
            {
                "type": "text",
                'text': question,
            },
            {
                "type": "image",
                "base64": __import__("base64").b64encode(
                    image_bytes
                ).decode("utf-8"),
                "mime-type":mime_type,
            },
        ]
    )
    
    model = get_gemini_model()
    response = await model.ainvoke([message])
    return extract_text_content(response.content)
