import asyncio

from openai import AsyncOpenAI, OpenAIError

from app.core.config import Settings
from app.core.exceptions import ExternalServiceError


class EmbeddingService:
    """Batched, concurrency-limited embeddings through any OpenAI-compatible endpoint."""

    def __init__(self, client: AsyncOpenAI, settings: Settings) -> None:
        self._client = client
        self._model = settings.embedding_model
        self._dimensions = settings.embedding_dimensions
        self._batch_size = settings.embedding_batch_size
        self._semaphore = asyncio.Semaphore(settings.embedding_concurrency)

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        batches = [texts[i : i + self._batch_size] for i in range(0, len(texts), self._batch_size)]
        results = await asyncio.gather(*(self._embed_batch(batch) for batch in batches))
        return [vector for batch in results for vector in batch]

    async def embed_query(self, text: str) -> list[float]:
        return (await self.embed_texts([text]))[0]

    async def _embed_batch(self, batch: list[str]) -> list[list[float]]:
        async with self._semaphore:
            try:
                response = await self._client.embeddings.create(model=self._model, input=batch, dimensions=self._dimensions)
            except OpenAIError as exc:
                raise ExternalServiceError("Embedding provider request failed") from exc
        vectors = [item.embedding for _, item in sorted(enumerate(response.data), key=lambda pair: pair[1].index if pair[1].index is not None else pair[0])]
        for vector in vectors:
            if len(vector) != self._dimensions:
                raise ExternalServiceError(
                    f"Embedding dimension mismatch: model returned {len(vector)}, "
                    f"EMBEDDING_DIMENSIONS={self._dimensions}"
                )
        return vectors
