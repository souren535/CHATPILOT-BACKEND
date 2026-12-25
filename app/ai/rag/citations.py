def build_rag_context(results: list[dict]):
    context_parts = []
    citations = []

    for index, result in enumerate(results, start=1):
        source_label = f"S{index}"
        page = result.get("page_number")
        page_text = str(page) if page is not None else "N/A"

        context_parts.append(
            f"[{source_label}]\n"
            f"Document: {result['filename']}\n"
            f"Page: {page_text}\n"
            f"Content:\n"
            f"{result['content']}"
        )
        citations.append({
            "source_label": source_label,
            "document_id": result["document_id"],
            "filename": result["filename"],
            "page_number": page,
            "chunk_id": result["chunk_id"],
            "chunk_index": result["chunk_index"],
        })

    return "\n\n".join(context_parts), citations
