from collections.abc import AsyncIterator, Sequence

from openai import AsyncOpenAI, OpenAIError

from app.core.config import Settings
from app.core.exceptions import ExternalServiceError


class LLMService:
    def __init__(self, client: AsyncOpenAI, settings: Settings) -> None:
        self._client = client
        self._model = settings.chat_model
        self._temperature = settings.chat_temperature

    async def stream_completion(self, messages: Sequence[dict[str, str]]) -> AsyncIterator[str]:
        """Yield content deltas. Closing the generator (client disconnect) closes the upstream stream."""
        try:
            stream = await self._client.chat.completions.create(
                model=self._model,
                messages=list(messages),  # type: ignore[arg-type]
                temperature=self._temperature,
                stream=True,
            )
            async with stream:
                async for event in stream:
                    if not event.choices:
                        continue
                    delta = event.choices[0].delta.content
                    if delta:
                        yield delta
        except OpenAIError as exc:
            raise ExternalServiceError("LLM provider request failed") from exc
