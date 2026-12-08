import uuid
from typing import Literal

from pydantic import BaseModel, Field


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=8000)


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    document_ids: list[uuid.UUID] | None = Field(
        default=None, description="Restrict the search to these documents (default: all READY documents)."
    )
    top_k: int | None = Field(default=None, ge=1, le=20)
    history: list[ChatTurn] = Field(default_factory=list, max_length=20)


class SourceOut(BaseModel):
    index: int
    document_id: uuid.UUID
    document_name: str
    page_number: int
    content: str
    similarity: float | None = None
