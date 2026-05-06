import logging

from fastapi import APIRouter, Depends, HTTPException, Header, Request
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.core.dependencies import (
    get_chat_service,
    get_circuit_breaker,
    get_cost_tracker,
    get_llm_provider,
)
from app.models.schemas import ChatRequest, ChatResponse
from app.providers.base import LLMProvider
from app.services.chat_service import ChatService
from app.services.circuit_breaker import CircuitBreaker, CircuitBreakerOpen
from app.services.cost_tracker import CostTracker, DAILY_LIMIT

logger = logging.getLogger(__name__)

# Rate limiter — keys requests by the caller's IP address.
# This same instance is attached to app.state.limiter in main.py.
limiter = Limiter(key_func=get_remote_address)

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/", response_model=ChatResponse)
@limiter.limit("10/minute")  # max 10 requests per IP per minute
async def post_chat(
    request: Request,          # slowapi requires Request as the first parameter
    body: ChatRequest,
    provider: LLMProvider = Depends(get_llm_provider),
    service: ChatService = Depends(get_chat_service),
    tracker: CostTracker = Depends(get_cost_tracker),
    breaker: CircuitBreaker = Depends(get_circuit_breaker),
    x_user_id: str = Header(default="anonymous"),  # caller passes X-User-ID header
) -> ChatResponse:

    # Guard 1: has this user used too many tokens today?
    if tracker.is_over_budget(x_user_id):
        tokens_today = tracker.get_usage(x_user_id)
        logger.warning("budget_exceeded", extra={
            "event": "budget_exceeded",
            "user_id": x_user_id,
            "tokens_today": tokens_today,
            "daily_limit": DAILY_LIMIT,
        })
        raise HTTPException(
            status_code=429,
            detail=(
                f"Daily token limit reached for '{x_user_id}'. "
                f"Used {tokens_today:,} / {DAILY_LIMIT:,} tokens today. "
                f"Resets at midnight."
            ),
        )

    # Guard 2: call the LLM (circuit breaker protection is inside service.reply).
    try:
        reply, count, tokens_used = service.reply(
            body.session_id, body.message, provider, breaker
        )
    except CircuitBreakerOpen:
        raise HTTPException(
            status_code=503,
            detail="AI service is temporarily down. Retry in 60 seconds.",
        )

    # Record the token cost after the call succeeds.
    tracker.record_usage(x_user_id, tokens_used)
    logger.info("request_done", extra={
        "event": "request_done",
        "user_id": x_user_id,
        "tokens_this_request": tokens_used,
        "tokens_today": tracker.get_usage(x_user_id),
    })

    return ChatResponse(reply=reply, session_id=body.session_id, message_count=count)


@router.get("/sessions/{session_id}")
async def get_session(
    session_id: str,
    service: ChatService = Depends(get_chat_service),
) -> dict:
    history = service.get_history(session_id)
    if history is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"session_id": session_id, "messages": history}


@router.delete("/sessions/{session_id}")
async def delete_session(
    session_id: str,
    service: ChatService = Depends(get_chat_service),
) -> dict:
    if not service.delete_session(session_id):
        raise HTTPException(status_code=404, detail="Session not found")
    return {"detail": f"Session '{session_id}' deleted"}
