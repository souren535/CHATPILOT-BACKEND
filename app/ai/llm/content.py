def extract_text_content(content) -> str:
    """Return only readable text from common LangChain response content shapes."""
    if isinstance(content, str):
        return content

    if isinstance(content, dict):
        text = content.get("text")
        return text if isinstance(text, str) else ""

    if isinstance(content, (list, tuple)):
        parts = []
        for block in content:
            text = extract_text_content(block)
            if text:
                parts.append(text)
        return "".join(parts)

    text = getattr(content, "text", None)
    return text if isinstance(text, str) else ""
