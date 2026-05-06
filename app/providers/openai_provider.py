from openai import OpenAI, OpenAIError
from fastapi import HTTPException
from app.providers.base import LLMProvider


class OpenAIProvider(LLMProvider):
    def __init__(self, api_key: str, model: str) -> None:
        self._client = OpenAI(api_key=api_key)
        self._model = model

    def chat(self, messages: list[dict]) -> tuple[str, int]:
        """Returns (reply_text, total_tokens_used)."""
        try:
            response = self._client.chat.completions.create(
                model=self._model,
                messages=messages,
            )
        except OpenAIError as e:
            raise HTTPException(status_code=502, detail=f"OpenAI error: {e}")
        reply = response.choices[0].message.content or ""
        tokens_used = response.usage.total_tokens if response.usage else len(reply.split())
        return reply, tokens_used
