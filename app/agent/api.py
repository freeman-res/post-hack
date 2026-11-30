from fastapi import APIRouter, Depends, HTTPException

from app.analytics.api import get_analytics
from app.analytics.service import Analytics, Forbidden
from app.core.deps import get_current_user
from app.users.models import User

from .context import build_context
from .provider import (OpenAICompatibleProvider, ProviderError,
                       configured, create_provider)
from .schemas import AgentAnswer, AgentRequest

router = APIRouter(prefix="/api/agent", tags=["agent"])


def get_provider() -> OpenAICompatibleProvider:
    if not configured():
        raise HTTPException(status_code=503, detail="AI model is not configured")
    return create_provider()


def facts(data: AgentRequest, analytics: Analytics) -> dict:
    try:
        return build_context(analytics, data.analytics_query())
    except Forbidden as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/status")
def status(user: User = Depends(get_current_user)) -> dict:
    from app.core.config import settings
    return {"configured": configured(), "model": settings.AI_MODEL if configured() else None}


@router.post("/context")
def context(data: AgentRequest, analytics: Analytics = Depends(get_analytics)) -> dict:
    return facts(data, analytics)


@router.post("/ask", response_model=AgentAnswer)
def ask(data: AgentRequest, analytics: Analytics = Depends(get_analytics),
        provider: OpenAICompatibleProvider = Depends(get_provider)) -> AgentAnswer:
    context_data = facts(data, analytics)
    try:
        answer = provider.answer(data.question, context_data)
    except ProviderError as exc:
        raise HTTPException(status_code=502, detail="AI model is temporarily unavailable") from exc
    return AgentAnswer(
        answer=answer, model=provider.model,
        source_counts=context_data["source_counts"],
        truncated=context_data["truncated"],
    )
