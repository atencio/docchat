import re
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Header, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.container import Container
from app.core.exceptions import InvalidSessionError
from app.services.document_service import DocumentService
from app.services.ingestion_service import IngestionService
from app.services.rag_service import RagService

_SESSION_ID = re.compile(r"^[A-Za-z0-9._:-]{1,64}$")


def get_container(request: Request) -> Container:
    return request.app.state.container


ContainerDep = Annotated[Container, Depends(get_container)]


async def get_db_session(container: ContainerDep) -> AsyncIterator[AsyncSession]:
    async with container.session_factory() as session:
        yield session


def get_session_id(
    container: ContainerDep,
    x_session_id: Annotated[str | None, Header()] = None,
) -> str:
    """Lightweight multi-tenancy: scope every query by the X-Session-Id header (guest by default)."""
    if x_session_id is None or x_session_id == "":
        return container.settings.default_session_id
    if not _SESSION_ID.match(x_session_id):
        raise InvalidSessionError("X-Session-Id must match [A-Za-z0-9._:-]{1,64}")
    return x_session_id


def get_document_service(
    session: Annotated[AsyncSession, Depends(get_db_session)], container: ContainerDep
) -> DocumentService:
    return DocumentService(session, container.settings)


def get_ingestion_service(container: ContainerDep) -> IngestionService:
    return container.ingestion


def get_rag_service(container: ContainerDep) -> RagService:
    return container.rag


SessionIdDep = Annotated[str, Depends(get_session_id)]
DocumentServiceDep = Annotated[DocumentService, Depends(get_document_service)]
IngestionServiceDep = Annotated[IngestionService, Depends(get_ingestion_service)]
RagServiceDep = Annotated[RagService, Depends(get_rag_service)]
