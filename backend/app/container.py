"""Composition root: builds long-lived singletons once at startup (explicit DI, no globals)."""
from dataclasses import dataclass

from openai import AsyncOpenAI
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.database import create_engine, create_session_factory
from app.services.embedding_service import EmbeddingService
from app.services.ingestion_service import IngestionService
from app.services.llm_service import LLMService
from app.services.rag_service import RagService

_PLACEHOLDER_KEY = "not-needed"  # local OpenAI-compatible servers ignore the key but the SDK requires one


@dataclass
class Container:
    settings: Settings
    engine: AsyncEngine
    session_factory: async_sessionmaker[AsyncSession]
    chat_client: AsyncOpenAI
    embedding_client: AsyncOpenAI
    ingestion: IngestionService
    rag: RagService

    async def aclose(self) -> None:
        await self.chat_client.close()
        await self.embedding_client.close()
        await self.engine.dispose()


def build_container(settings: Settings) -> Container:
    engine = create_engine(settings)
    session_factory = create_session_factory(engine)

    chat_client = AsyncOpenAI(
        api_key=settings.openai_api_key.get_secret_value() or _PLACEHOLDER_KEY,
        base_url=settings.openai_base_url or None,
        timeout=settings.llm_timeout_seconds,
        max_retries=settings.llm_max_retries,
    )
    embedding_key = settings.embedding_api_key.get_secret_value() if settings.embedding_api_key else ""
    embedding_client = AsyncOpenAI(
        api_key=embedding_key or settings.openai_api_key.get_secret_value() or _PLACEHOLDER_KEY,
        base_url=settings.embedding_base_url or settings.openai_base_url or None,
        timeout=settings.llm_timeout_seconds,
        max_retries=settings.llm_max_retries,
    )

    embeddings = EmbeddingService(embedding_client, settings)
    llm = LLMService(chat_client, settings)
    return Container(
        settings=settings,
        engine=engine,
        session_factory=session_factory,
        chat_client=chat_client,
        embedding_client=embedding_client,
        ingestion=IngestionService(session_factory, embeddings, settings),
        rag=RagService(session_factory, embeddings, llm, settings),
    )
