from abc import ABC, abstractmethod


class LLMProvider(ABC):
    @abstractmethod
    def chat(self, messages: list[dict]) -> tuple[str, int]:
        """Send messages, return (assistant_reply, tokens_used)."""
        ...
