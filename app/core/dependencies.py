from functools import lru_cache

from app.core.config import get_settings
from app.providers.openai_provider import OpenAIProvider
from app.services.chat_service import ChatService
from app.services.cost_tracker import CostTracker
from app.services.circuit_breaker import CircuitBreaker


@lru_cache
def get_llm_provider() -> OpenAIProvider:
    settings = get_settings()
    return OpenAIProvider(api_key=settings.openai_api_key, model=settings.default_model)


@lru_cache
def get_chat_service() -> ChatService:
    return ChatService()


@lru_cache
def get_cost_tracker() -> CostTracker:
    return CostTracker()


@lru_cache
def get_circuit_breaker() -> CircuitBreaker:
    return CircuitBreaker(failure_threshold=5, recovery_timeout=60)
