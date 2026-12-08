from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.api.deps import RagServiceDep, SessionIdDep
from app.schemas.chat import ChatRequest

router = APIRouter(tags=["chat"])

SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",  # disable proxy buffering (nginx / ALB) so tokens flush immediately
}


@router.post(
    "/chat",
    summary="Ask a question (SSE: sources first, then tokens)",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {}}}},
)
async def chat(payload: ChatRequest, session_id: SessionIdDep, rag: RagServiceDep) -> StreamingResponse:
    # Retrieval runs *before* the stream starts so failures surface as proper HTTP errors.
    chunks = await rag.retrieve(session_id, payload)
    return StreamingResponse(rag.stream(payload, chunks), media_type="text/event-stream", headers=SSE_HEADERS)
