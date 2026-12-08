import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document, DocumentStatus


class DocumentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, document: Document) -> Document:
        self._session.add(document)
        await self._session.flush()
        await self._session.refresh(document)
        return document

    async def get(self, document_id: uuid.UUID, session_id: str) -> Document | None:
        stmt = select(Document).where(Document.id == document_id, Document.session_id == session_id)
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def list_by_session(self, session_id: str, limit: int = 200) -> list[Document]:
        stmt = (
            select(Document)
            .where(Document.session_id == session_id)
            .order_by(Document.created_at.desc())
            .limit(limit)
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def delete(self, document: Document) -> None:
        await self._session.delete(document)
        await self._session.flush()

    async def mark_ready(self, document_id: uuid.UUID, page_count: int, chunk_count: int) -> None:
        await self._session.execute(
            update(Document)
            .where(Document.id == document_id)
            .values(
                status=DocumentStatus.READY,
                page_count=page_count,
                chunk_count=chunk_count,
                error_message=None,
            )
        )

    async def mark_failed(self, document_id: uuid.UUID, message: str) -> None:
        await self._session.execute(
            update(Document)
            .where(Document.id == document_id)
            .values(status=DocumentStatus.FAILED, error_message=message[:500])
        )

    async def fail_stale_processing(self, older_than: timedelta) -> int:
        """Mark documents orphaned by a crash/restart (stuck in PROCESSING) as FAILED."""
        cutoff = datetime.now(timezone.utc) - older_than
        result = await self._session.execute(
            update(Document)
            .where(Document.status == DocumentStatus.PROCESSING, Document.created_at < cutoff)
            .values(status=DocumentStatus.FAILED, error_message="Processing was interrupted; please upload again")
        )
        return result.rowcount or 0
