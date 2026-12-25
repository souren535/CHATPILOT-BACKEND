import re

def validate_citation_labels(
    answer: str,
    citations: list[dict],
) -> list[dict]:
    referenced_labels = {
        label.upper()
        for label in re.findall(r"\[(s\d+)\]", answer, re.IGNORECASE)
    }
    
    return [
        citation
        for citation in citations
        if citation.get("source_label") in referenced_labels
    ]
