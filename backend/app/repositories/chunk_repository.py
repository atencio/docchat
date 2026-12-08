import re
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TypedDict

from sqlalchemy import func, insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chunk import Chunk
from app.models.document import Document, DocumentStatus

_INSERT_BATCH = 500
_WORD = re.compile(r"[^\W_]{4,}")


class ChunkRecord(TypedDict):
    page_number: int
    chunk_index: int
    content: str
    embedding: list[float]


@dataclass(frozen=True, slots=True)
class RetrievedChunk:
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_name: str
    page_number: int
    content: str
    similarity: float | None = None  # cosine similarity (only known for vector hits)
    score: float = 0.0  # fused ranking score


def build_or_tsquery(text: str, max_terms: int = 16) -> str | None:
    """Turn free text into an OR-ed `to_tsquery` expression (only \\w characters, so it is injection-safe)."""
    terms = list(dict.fromkeys(word.lower() for word in _WORD.findall(text)))[:max_terms]
    return " | ".join(terms) or None


def _scope(session_id: str, document_ids: Sequence[uuid.UUID] | None) -> list:
    conditions = [Document.session_id == session_id, Document.status == DocumentStatus.READY]
    if document_ids:
        conditions.append(Document.id.in_(document_ids))
    return conditions


class ChunkRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add_many(self, document_id: uuid.UUID, records: Sequence[ChunkRecord]) -> None:
        for start in range(0, len(records), _INSERT_BATCH):
            batch = records[start : start + _INSERT_BATCH]
            await self._session.execute(
                insert(Chunk), [{"document_id": document_id, **record} for record in batch]
            )

    async def search_vector(
        self,
        embedding: list[float],
        session_id: str,
        document_ids: Sequence[uuid.UUID] | None,
        limit: int,
    ) -> list[RetrievedChunk]:
        distance = Chunk.embedding.cosine_distance(embedding).label("distance")
        stmt = (
            select(Chunk.id, Chunk.document_id, Document.filename, Chunk.page_number, Chunk.content, distance)
            .join(Document, Document.id == Chunk.document_id)
            .where(*_scope(session_id, document_ids))
            .order_by(distance)
            .limit(limit)
        )
        rows = (await self._session.execute(stmt)).all()
        return [
            RetrievedChunk(
                chunk_id=row.id,
                document_id=row.document_id,
                document_name=row.filename,
                page_number=row.page_number,
                content=row.content,
                similarity=1.0 - float(row.distance),
            )
            for row in rows
        ]

    async def search_fulltext(
        self,
        query: str,
        session_id: str,
        document_ids: Sequence[uuid.UUID] | None,
        limit: int,
    ) -> list[RetrievedChunk]:
        expression = build_or_tsquery(query)
        if expression is None:
            return []
        tsquery = func.to_tsquery("simple", expression)
        rank = func.ts_rank_cd(Chunk.tsv, tsquery).label("rank")
        stmt = (
            select(Chunk.id, Chunk.document_id, Document.filename, Chunk.page_number, Chunk.content, rank)
            .join(Document, Document.id == Chunk.document_id)
            .where(*_scope(session_id, document_ids), Chunk.tsv.op("@@")(tsquery))
            .order_by(rank.desc())
            .limit(limit)
        )
        rows = (await self._session.execute(stmt)).all()
        return [
            RetrievedChunk(
                chunk_id=row.id,
                document_id=row.document_id,
                document_name=row.filename,
                page_number=row.page_number,
                content=row.content,
            )
            for row in rows
        ]
