from typing import TypedDict
from uuid import UUID

class ResearchState(TypedDict, total=False):
     question: str
     owner_id:UUID
     project_id: UUID | None
     conversation_id: UUID | None
     
      # Source selection
     source_mode: str

    # Retrieved evidence
     document_results: list[dict]
     web_results: list[dict]

    # Final response
     answer: str
     citations: list[dict]

    # Error handling
     error: str | None