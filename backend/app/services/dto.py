"""Plain data carriers shared by the ingestion pipeline stages."""
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PageText:
    page_number: int  # 1-based
    text: str


@dataclass(frozen=True, slots=True)
class TextChunk:
    page_number: int
    chunk_index: int  # global, 0-based, unique per document
    content: str
