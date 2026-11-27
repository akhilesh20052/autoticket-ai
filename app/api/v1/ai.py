from fastapi import APIRouter, Depends, status
from app.core.dependencies import get_current_user
from app.models.user import User
from app.schemas.ai import (
    AIClassifyRequest, AIClassifyResponse,
    AIPriorityResponse, AISuggestReplyRequest,
    AISuggestReplyResponse, AIComprehensiveAnalysis,
    AIDeflectRequest, AIDeflectResponse
)
from app.services.ai_service import ai_service
from app.services.knowledge_base import search_knowledge_base

router = APIRouter(prefix="/ai", tags=["AI Engine"])

@router.post("/deflect", response_model=AIDeflectResponse)
async def deflect_ticket(
    req: AIDeflectRequest,
    current_user: User = Depends(get_current_user)
):
    """
    Self-Service Ticket Deflection:
    Analyzes ticket title/description in real-time and recommends knowledge base articles
    to resolve user problems instantly before ticket submission.
    """
    deflection_data = ai_service.deflect_query(title=req.title, description=req.description or "")
    return AIDeflectResponse(**deflection_data)

@router.post("/classify", response_model=AIClassifyResponse)
async def classify_ticket(
    req: AIClassifyRequest,
    current_user: User = Depends(get_current_user)
):
    """Classify ticket title and description into an intent category."""
    analysis = await ai_service.analyze_ticket(title=req.title, description=req.description)
    return AIClassifyResponse(
        category=analysis.category,
        confidence_score=analysis.confidence_score,
        explanation=f"Detected category '{analysis.category.value}' with confidence {int(analysis.confidence_score * 100)}% based on keywords and intent patterns."
    )

@router.post("/priority", response_model=AIPriorityResponse)
async def detect_priority(
    req: AIClassifyRequest,
    current_user: User = Depends(get_current_user)
):
    """Detect urgency level, sentiment score, and recommended priority."""
    analysis = await ai_service.analyze_ticket(title=req.title, description=req.description)
    return AIPriorityResponse(
        priority=analysis.priority,
        urgency_score=analysis.urgency_score,
        sentiment=analysis.sentiment,
        sentiment_score=analysis.sentiment_score,
        rationale=f"Assigned {analysis.priority.value.upper()} priority based on urgency score {analysis.urgency_score}/10 and customer sentiment ({analysis.sentiment})."
    )

@router.post("/suggest-reply", response_model=AISuggestReplyResponse)
async def suggest_reply(
    req: AISuggestReplyRequest,
    current_user: User = Depends(get_current_user)
):
    """Generate context-aware, knowledge-grounded response suggestion."""
    analysis = await ai_service.analyze_ticket(
        title=req.title,
        description=req.description,
        customer_name=req.customer_name or "Customer"
    )
    kb_articles = search_knowledge_base(f"{req.title} {req.description}")
    sources = [f"{a['id']}: {a['title']}" for a in kb_articles]

    return AISuggestReplyResponse(
        suggested_response=analysis.suggested_response,
        key_points_addressed=[
            f"Acknowledged issue and customer emotion ({analysis.sentiment})",
            f"Addressed root domain: {analysis.category.value}",
            f"Provided SLA assurance ({int(analysis.estimated_resolution_hours)}h target)"
        ],
        knowledge_sources_used=sources
    )

@router.post("/analyze", response_model=AIComprehensiveAnalysis)
async def analyze_ticket_comprehensive(
    req: AIClassifyRequest,
    current_user: User = Depends(get_current_user)
):
    """Run full multi-agent triage: classification, priority, sentiment, tags, and suggested reply."""
    return await ai_service.analyze_ticket(
        title=req.title,
        description=req.description,
        customer_name="Customer"
    )
