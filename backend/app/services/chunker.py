"""Boundary-aware sliding-window chunking with overlap.

Chunks never span pages, so every chunk maps to exactly one page number for citations.
"""
import re
from collections.abc import Iterable

from app.services.dto import PageText, TextChunk

# Preferred cut points, strongest first.
_SEPARATORS = ("\n\n", "\n", ". ", "? ", "! ", "; ", ", ", " ")
_HYPHENATED = re.compile(r"(\w)-\n(\w)")
_INLINE_WS = re.compile(r"[ \t\f\v]+")
_AROUND_NL = re.compile(r" ?\n ?")
_MANY_NL = re.compile(r"\n{3,}")


def normalize_text(text: str) -> str:
    text = text.replace("\x00", "").replace("\r\n", "\n")
    text = _HYPHENATED.sub(r"\1\2", text)
    text = _INLINE_WS.sub(" ", text)
    text = _AROUND_NL.sub("\n", text)
    text = _MANY_NL.sub("\n\n", text)
    return text.strip()


def split_text(text: str, chunk_size: int, overlap: int) -> list[str]:
    if not text:
        return []
    if len(text) <= chunk_size:
        return [text]

    chunks: list[str] = []
    length = len(text)
    min_cut = int(chunk_size * 0.5)  # never cut so early that chunks become tiny
    start = 0
    while start < length:
        end = min(start + chunk_size, length)
        if end < length:
            window = text[start:end]
            for separator in _SEPARATORS:
                index = window.rfind(separator)
                if index >= min_cut:
                    end = start + index + len(separator)
                    break
        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= length:
            break
        next_start = max(end - overlap, start + 1)
        while next_start < end and not text[next_start - 1].isspace():
            next_start += 1  # snap forward to a word boundary: never start mid-word
        start = next_start
    return chunks


def build_chunks(pages: Iterable[PageText], chunk_size: int, overlap: int) -> list[TextChunk]:
    chunks: list[TextChunk] = []
    for page in pages:
        for content in split_text(normalize_text(page.text), chunk_size, overlap):
            chunks.append(TextChunk(page_number=page.page_number, chunk_index=len(chunks), content=content))
    return chunks
