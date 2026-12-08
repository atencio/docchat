import logging
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import timedelta

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.router import api_router
from app.container import Container, build_container
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, request_id_ctx
from app.repositories.document_repository import DocumentRepository

logger = logging.getLogger(__name__)


async def _recover_interrupted_documents(container: Container) -> None:
    """BackgroundTasks are in-process: a crash/redeploy can orphan PROCESSING documents. Fail them explicitly."""
    try:
        async with container.session_factory() as session:
            count = await DocumentRepository(session).fail_stale_processing(
                timedelta(minutes=container.settings.stale_processing_minutes)
            )
            await session.commit()
        if count:
            logger.warning("marked stale documents as FAILED", extra={"count": count})
    except Exception:
        logger.warning("stale-document recovery skipped (is the database migrated?)", exc_info=True)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(settings.log_level)
    container = build_container(settings)
    app.state.container = container
    await _recover_interrupted_documents(container)
    logger.info("application started", extra={"environment": settings.environment, "version": __version__})
    yield
    await container.aclose()
    logger.info("application stopped")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, version=__version__, lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )

    @app.middleware("http")
    async def request_context(request: Request, call_next) -> Response:  # type: ignore[no-untyped-def]
        request_id = (request.headers.get("x-request-id") or uuid.uuid4().hex)[:64]
        token = request_id_ctx.set(request_id)
        started = time.perf_counter()
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = request_id
            logger.info(
                "request",
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "status": response.status_code,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                },
            )
            return response
        finally:
            request_id_ctx.reset(token)

    register_exception_handlers(app)
    app.include_router(api_router, prefix="/api/v1")
    return app


app = create_app()
