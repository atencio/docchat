import re
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.exceptions import InvalidFileError, NotFoundError, PayloadTooLargeError
from app.models.document import Document, DocumentStatus
from app.repositories.document_repository import DocumentRepository


def _safe_filename(filename: str | None) -> str:
    name = re.split(r"[\\/]", filename or "")[-1].strip() or "document.pdf"
    return name[:255]


class DocumentService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._settings = settings
        self._documents = DocumentRepository(session)

    async def register(self, *, session_id: str, filename: str | None, data: bytes) -> Document:
        """Validate the upload and persist a PROCESSING record (committed before background work starts)."""
        if not data:
            raise InvalidFileError("The uploaded file is empty")
        if len(data) > self._settings.max_upload_bytes:
            raise PayloadTooLargeError(f"File exceeds the {self._settings.max_upload_mb} MB limit")
        if b"%PDF-" not in data[:1024]:
            raise InvalidFileError("Only valid PDF files are supported")

        document = Document(
            session_id=session_id,
            filename=_safe_filename(filename),
            size_bytes=len(data),
            status=DocumentStatus.PROCESSING,
        )
        await self._documents.add(document)
        await self._session.commit()
        return document

    async def list(self, session_id: str) -> list[Document]:
        return await self._documents.list_by_session(session_id)

    async def get(self, session_id: str, document_id: uuid.UUID) -> Document:
        document = await self._documents.get(document_id, session_id)
        if document is None:
            raise NotFoundError("Document not found")
        return document

    async def delete(self, session_id: str, document_id: uuid.UUID) -> None:
        document = await self.get(session_id, document_id)
        await self._documents.delete(document)
        await self._session.commit()
