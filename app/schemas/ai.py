from typing import List, Optional
from pydantic import BaseModel, Field
from app.models.ticket import TicketCategory, TicketPriority

class AIClassifyRequest(BaseModel):
    title: str
    description: str

class AIClassifyResponse(BaseModel):
    category: TicketCategory
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    explanation: str

class AIPriorityResponse(BaseModel):
    priority: TicketPriority
    urgency_score: float = Field(..., ge=0.0, le=10.0)
    sentiment: str  # positive, neutral, negative, frustrated
    sentiment_score: float = Field(..., ge=-1.0, le=1.0)
    rationale: str

class AISuggestReplyRequest(BaseModel):
    ticket_id: Optional[int] = None
    title: str
    description: str
    customer_name: Optional[str] = "Customer"
    tone: str = "empathetic"  # empathetic, professional, direct

class AISuggestReplyResponse(BaseModel):
    suggested_response: str
    key_points_addressed: List[str] = []
    knowledge_sources_used: List[str] = []

class AIComprehensiveAnalysis(BaseModel):
    category: TicketCategory
    confidence_score: float
    priority: TicketPriority
    urgency_score: float
    sentiment: str
    sentiment_score: float
    summary: str
    tags: List[str] = []
    estimated_resolution_hours: float
    suggested_response: str

class DeflectionArticle(BaseModel):
    id: str
    category: str
    title: str
    content: str
    relevance_score: float

class AIDeflectRequest(BaseModel):
    title: str
    description: Optional[str] = ""

class AIDeflectResponse(BaseModel):
    recommended_articles: List[DeflectionArticle] = []
    has_high_confidence_match: bool = False
    suggested_category: Optional[TicketCategory] = None

class AIToneReplyRequest(BaseModel):
    tone: str = "empathetic"  # empathetic, technical, executive, concise
