"""Retrieval-augmented generation: hybrid retrieval (pgvector + full-text, fused with RRF) + SSE streaming."""
import asyncio
import json
import logging
import time
from collections.abc import AsyncIterator
from dataclasses import replace
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.exceptions import AppError
from app.repositories.chunk_repository import ChunkRepository, RetrievedChunk
from app.schemas.chat import ChatRequest, SourceOut
from app.services.embedding_service import EmbeddingService
from app.services.llm_service import LLMService

logger = logging.getLogger(__name__)

RRF_K = 60

SYSTEM_PROMPT = (
    "You are a precise assistant that answers questions using ONLY the provided context excerpts "
    "taken from the user's documents.\n"
    "Rules:\n"
    "- If the context does not contain the answer, say so clearly. Never invent facts.\n"
    "- Cite the excerpts you rely on with bracketed numbers such as [1] or [2][3], matching the excerpt numbers.\n"
    "- Answer in the same language as the user's question.\n"
    "- Use Markdown (lists, bold, code blocks) when it helps readability. Be concise."
)

NO_CONTEXT_MESSAGE = (
    "No encontré información relevante en los documentos seleccionados. "
    "/ I couldn't find relevant information in the selected documents."
)


def format_sse(event: str, data: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def reciprocal_rank_fusion(rankings: list[list[RetrievedChunk]], k: int = RRF_K) -> list[RetrievedChunk]:
    """Merge ranked lists: score(d) = sum(1 / (k + rank_i(d))). Robust to incomparable score scales."""
    scores: dict[Any, float] = {}
    best: dict[Any, RetrievedChunk] = {}
    for ranking in rankings:
        for rank, hit in enumerate(ranking, start=1):
            scores[hit.chunk_id] = scores.get(hit.chunk_id, 0.0) + 1.0 / (k + rank)
            current = best.get(hit.chunk_id)
            if current is None or (current.similarity is None and hit.similarity is not None):
                best[hit.chunk_id] = hit
    ordered = sorted(scores, key=lambda chunk_id: scores[chunk_id], reverse=True)
    return [replace(best[chunk_id], score=scores[chunk_id]) for chunk_id in ordered]


class RagService:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        embeddings: EmbeddingService,
        llm: LLMService,
        settings: Settings,
    ) -> None:
        self._session_factory = session_factory
        self._embeddings = embeddings
        self._llm = llm
        self._settings = settings

    async def retrieve(self, session_id: str, request: ChatRequest) -> list[RetrievedChunk]:
        started = time.perf_counter()
        top_k = request.top_k or self._settings.top_k
        pool = max(self._settings.candidate_pool, top_k)

        embedding = await self._embeddings.embed_query(request.question)
        # The DB connection is released right after retrieval: it is never held while the LLM streams.
        async with self._session_factory() as session:
            repository = ChunkRepository(session)
            vector_hits = await repository.search_vector(embedding, session_id, request.document_ids, pool)
            text_hits = await repository.search_fulltext(request.question, session_id, request.document_ids, pool)

        vector_hits = [h for h in vector_hits if (h.similarity or 0.0) >= self._settings.min_similarity]
        fused = reciprocal_rank_fusion([vector_hits, text_hits])[:top_k]
        logger.info(
            "retrieval finished",
            extra={
                "vector_hits": len(vector_hits),
                "text_hits": len(text_hits),
                "returned": len(fused),
                "duration_ms": round((time.perf_counter() - started) * 1000),
            },
        )
        return fused

    async def stream(self, request: ChatRequest, chunks: list[RetrievedChunk]) -> AsyncIterator[str]:
        """SSE events: `sources` (once, first) -> `token` (many) -> `done`; `error` on failure."""
        sources = [
            SourceOut(
                index=index,
                document_id=chunk.document_id,
                document_name=chunk.document_name,
                page_number=chunk.page_number,
                content=chunk.content,
                similarity=None if chunk.similarity is None else round(chunk.similarity, 4),
            ).model_dump(mode="json")
            for index, chunk in enumerate(chunks, start=1)
        ]
        yield format_sse("sources", sources)

        try:
            if not chunks:
                yield format_sse("token", {"delta": NO_CONTEXT_MESSAGE})
            else:
                async for delta in self._llm.stream_completion(self._build_messages(request, chunks)):
                    yield format_sse("token", {"delta": delta})
        except AppError as exc:
            yield format_sse("error", {"code": exc.code, "message": exc.message})
        except asyncio.CancelledError:
            raise  # client disconnected: propagate so the upstream LLM stream is closed
        except Exception:
            logger.exception("chat stream crashed")
            yield format_sse("error", {"code": "internal_error", "message": "Unexpected error while answering"})
        yield format_sse("done", {})

    def _build_messages(self, request: ChatRequest, chunks: list[RetrievedChunk]) -> list[dict[str, str]]:
        context = "\n\n".join(
            f"[{index}] (document: {chunk.document_name}, page {chunk.page_number})\n{chunk.content}"
            for index, chunk in enumerate(chunks, start=1)
        )
        history = request.history[-self._settings.max_history_turns :]
        messages: list[dict[str, str]] = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages.extend({"role": turn.role, "content": turn.content} for turn in history)
        messages.append(
            {"role": "user", "content": f"Context excerpts:\n\n{context}\n\nQuestion: {request.question}"}
        )
        return messages
