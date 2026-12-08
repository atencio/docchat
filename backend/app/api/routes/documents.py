import uuid

from fastapi import APIRouter, BackgroundTasks, File, Response, UploadFile, status

from app.api.deps import ContainerDep, DocumentServiceDep, IngestionServiceDep, SessionIdDep
from app.schemas.document import DocumentOut

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post(
    "",
    response_model=DocumentOut,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Upload a PDF (processed asynchronously)",
)
async def upload_document(
    background_tasks: BackgroundTasks,
    session_id: SessionIdDep,
    service: DocumentServiceDep,
    ingestion: IngestionServiceDep,
    container: ContainerDep,
    file: UploadFile = File(..., description="PDF file"),
) -> DocumentOut:
    # Read at most limit+1 bytes: oversized uploads are rejected without buffering them entirely.
    data = await file.read(container.settings.max_upload_bytes + 1)
    document = await service.register(session_id=session_id, filename=file.filename, data=data)
    background_tasks.add_task(ingestion.process, document.id, data)
    return DocumentOut.model_validate(document)


@router.get("", response_model=list[DocumentOut], summary="List documents of the current session")
async def list_documents(session_id: SessionIdDep, service: DocumentServiceDep) -> list[DocumentOut]:
    documents = await service.list(session_id)
    return [DocumentOut.model_validate(d) for d in documents]


@router.get("/{document_id}", response_model=DocumentOut, summary="Get one document (status polling)")
async def get_document(
    document_id: uuid.UUID, session_id: SessionIdDep, service: DocumentServiceDep
) -> DocumentOut:
    return DocumentOut.model_validate(await service.get(session_id, document_id))


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a document and its chunks")
async def delete_document(
    document_id: uuid.UUID, session_id: SessionIdDep, service: DocumentServiceDep
) -> Response:
    await service.delete(session_id, document_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
