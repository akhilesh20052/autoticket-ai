from datetime import datetime
from typing import Optional, List, Any
from pydantic import BaseModel, Field, ConfigDict
from app.models.ticket import TicketStatus, TicketPriority, TicketCategory
from app.schemas.user import UserResponse
from app.schemas.message import MessageResponse

class AuditLogResponse(BaseModel):
    id: int
    ticket_id: int
    actor_id: Optional[int] = None
    action: str
    old_value: Optional[str] = None
    new_value: Optional[str] = None
    details: Optional[str] = None
    timestamp: datetime
    actor: Optional[UserResponse] = None

    model_config = ConfigDict(from_attributes=True)

class TicketBase(BaseModel):
    title: str = Field(..., min_length=3, max_length=255)
    description: str = Field(..., min_length=5)
    category: Optional[TicketCategory] = None
    priority: Optional[TicketPriority] = None

class TicketCreate(TicketBase):
    auto_ai_enrich: bool = True  # If true, runs AI categorization, priority & reply draft automatically!

class TicketUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[TicketStatus] = None
    priority: Optional[TicketPriority] = None
    category: Optional[TicketCategory] = None
    assigned_to_id: Optional[int] = None

class TicketAssign(BaseModel):
    assigned_to_id: Optional[int] = None  # None unassigns

class CSATFeedbackRequest(BaseModel):
    rating: int = Field(..., ge=1, le=5)
    feedback: Optional[str] = None

class TicketResponse(BaseModel):
    id: int
    ticket_number: str
    title: str
    description: str
    status: TicketStatus
    priority: TicketPriority
    category: TicketCategory
    customer_id: int
    assigned_to_id: Optional[int] = None
    ai_confidence_score: Optional[float] = None
    ai_sentiment: Optional[str] = None
    ai_sentiment_score: Optional[float] = None
    ai_urgency_score: Optional[float] = None
    ai_suggested_response: Optional[str] = None
    ai_summary: Optional[str] = None
    ai_detected_tags: Optional[List[Any]] = None
    ai_estimated_resolution_hours: Optional[float] = None
    sla_deadline: Optional[datetime] = None
    is_sla_breached: bool = False
    csat_rating: Optional[int] = None
    csat_feedback: Optional[str] = None
    csat_submitted_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    resolved_at: Optional[datetime] = None
    customer: Optional[UserResponse] = None
    assigned_agent: Optional[UserResponse] = None

    model_config = ConfigDict(from_attributes=True)

class TicketDetailResponse(TicketResponse):
    messages: List[MessageResponse] = []
    audit_logs: List[AuditLogResponse] = []

class TicketListResponse(BaseModel):
    total: int
    tickets: List[TicketResponse]
    skip: int
    limit: int
