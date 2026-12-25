from langchain_text_splitters import RecursiveCharacterTextSplitter


def get_text_splitter():
    return RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200,
        separators=["\n\n", "\n", ". ", " ", ""],
        add_start_index=True,
    )

def chunk_pages(pages: list[dict]) -> list[dict]:
    splitter = get_text_splitter()
    chunks = []
    
    for page in pages:
        text = page["text"]
        page_number = page.get("page_number")
        
        split_docs = splitter.create_documents(
            texts=[text],
            metadatas=[{"page_number": page_number}]
        )
        
        for split_doc in split_docs:
            chunks.append({
                "content": split_doc.page_content,
                "page_number": page_number,
                "start_index": split_doc.metadata.get("start_index")
            })
    
    return chunks

