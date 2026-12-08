"""Background ingestion pipeline: extract -> chunk -> embed -> persist -> mark READY/FAILED."""
import asyncio
import logging
import time
import uuid

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.exceptions import AppError, DocumentProcessingError
from app.repositories.chunk_repository import ChunkRecord, ChunkRepository
from app.repositories.document_repository import DocumentRepository
from app.services.chunker import build_chunks
from app.services.embedding_service import EmbeddingService
from app.services.pdf_extractor import extract_pages

logger = logging.getLogger(__name__)


class IngestionService:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        embeddings: EmbeddingService,
        settings: Settings,
    ) -> None:
        self._session_factory = session_factory
        self._embeddings = embeddings
        self._settings = settings
        # Bounds memory/CPU/API pressure when many PDFs are uploaded at once.
        self._semaphore = asyncio.Semaphore(settings.max_concurrent_ingestions)

    async def process(self, document_id: uuid.UUID, data: bytes) -> None:
        """Entry point scheduled via BackgroundTasks. Never raises: failures become FAILED status."""
        async with self._semaphore:
            started = time.perf_counter()
            try:
                chunk_count = await self._run(document_id, data)
            except Exception as exc:
                if isinstance(exc, AppError):
                    message = exc.message
                    logger.warning("ingestion failed", extra={"document_id": str(document_id), "reason": message})
                else:
                    message = "Unexpected error while processing the document"
                    logger.exception("ingestion crashed", extra={"document_id": str(document_id)})
                await self._mark_failed(document_id, message)
                return
            logger.info(
                "ingestion finished",
                extra={
                    "document_id": str(document_id),
                    "chunks": chunk_count,
                    "duration_ms": round((time.perf_counter() - started) * 1000),
                },
            )

    async def _run(self, document_id: uuid.UUID, data: bytes) -> int:
        pages, page_count = await asyncio.to_thread(extract_pages, data)
        chunks = await asyncio.to_thread(
            build_chunks, pages, self._settings.chunk_size, self._settings.chunk_overlap
        )
        if not chunks:
            raise DocumentProcessingError("No extractable text found (scanned PDFs would need OCR)")

        vectors = await self._embeddings.embed_texts([chunk.content for chunk in chunks])
        records: list[ChunkRecord] = [
            {
                "page_number": chunk.page_number,
                "chunk_index": chunk.chunk_index,
                "content": chunk.content,
                "embedding": vector,
            }
            for chunk, vector in zip(chunks, vectors, strict=True)
        ]

        # One short transaction: chunks and status flip atomically (no READY document without chunks).
        async with self._session_factory() as session:
            async with session.begin():
                await ChunkRepository(session).add_many(document_id, records)
                await DocumentRepository(session).mark_ready(document_id, page_count, len(records))
        return len(records)

    async def _mark_failed(self, document_id: uuid.UUID, message: str) -> None:
        try:
            async with self._session_factory() as session:
                async with session.begin():
                    await DocumentRepository(session).mark_failed(document_id, message)
        except Exception:
            logger.exception("could not persist FAILED status", extra={"document_id": str(document_id)})
