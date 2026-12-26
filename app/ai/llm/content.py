import html
import re


_ESCAPED_MARKDOWN = re.compile(r"\\([\\`*_{}\[\]()#+\-.!>])")


def normalize_model_text(text: str) -> str:
    """Normalize common escaped Markdown and HTML entities in model output."""
    text = html.unescape(text)
    text = _ESCAPED_MARKDOWN.sub(r"\1", text)
    return re.sub(r"\\(?=\r?$)", "", text, flags=re.MULTILINE)


def extract_text_content(content) -> str:
    """Return only readable text from common LangChain response content shapes."""
    if isinstance(content, str):
        return normalize_model_text(content)

    if isinstance(content, dict):
        text = content.get("text")
        return normalize_model_text(text) if isinstance(text, str) else ""

    if isinstance(content, (list, tuple)):
        parts = []
        for block in content:
            text = extract_text_content(block)
            if text:
                parts.append(text)
        return normalize_model_text("".join(parts))

    text = getattr(content, "text", None)
    return normalize_model_text(text) if isinstance(text, str) else ""
