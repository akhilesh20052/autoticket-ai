from datetime import datetime, timezone
import enum
from sqlalchemy import Column, Integer, String, Text, Float, DateTime, Enum, ForeignKey, JSON, Boolean
from sqlalchemy.orm import relationship
from app.core.database import Base

class TicketStatus(str, enum.Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED = "closed"

class TicketPriority(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"

class TicketCategory(str, enum.Enum):
    BILLING = "billing"
    TECHNICAL = "technical"
    ACCOUNT = "account"
    FEATURE_REQUEST = "feature_request"
    BUG = "bug"
    GENERAL = "general"

class Ticket(Base):
    __tablename__ = "tickets"

    id = Column(Integer, primary_key=True, index=True)
    ticket_number = Column(String(50), unique=True, index=True, nullable=False)
    title = Column(String(255), nullable=False, index=True)
    description = Column(Text, nullable=False)
    
    # Categorization and status
    status = Column(Enum(TicketStatus), default=TicketStatus.OPEN, nullable=False, index=True)
    priority = Column(Enum(TicketPriority), default=TicketPriority.MEDIUM, nullable=False, index=True)
    category = Column(Enum(TicketCategory), default=TicketCategory.GENERAL, nullable=False, index=True)
    
    # Foreign Keys
    customer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    assigned_to_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    
    # AI Enrichment Attributes
    ai_confidence_score = Column(Float, default=0.0, nullable=True)
    ai_sentiment = Column(String(50), default="neutral", nullable=True)
    ai_sentiment_score = Column(Float, default=0.0, nullable=True)  # -1.0 to 1.0
    ai_urgency_score = Column(Float, default=5.0, nullable=True)    # 0 to 10
    ai_suggested_response = Column(Text, nullable=True)
    ai_summary = Column(String(500), nullable=True)
    ai_detected_tags = Column(JSON, default=list, nullable=True)
    ai_estimated_resolution_hours = Column(Float, default=24.0, nullable=True)
    
    # SLA Management
    sla_deadline = Column(DateTime, nullable=True, index=True)
    is_sla_breached = Column(Boolean, default=False, nullable=False, index=True)

    # Customer Satisfaction (CSAT)
    csat_rating = Column(Integer, nullable=True)  # 1 to 5
    csat_feedback = Column(Text, nullable=True)
    csat_submitted_at = Column(DateTime, nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)
    resolved_at = Column(DateTime, nullable=True)

    # Relationships
    customer = relationship("User", back_populates="created_tickets", foreign_keys=[customer_id])
    assigned_agent = relationship("User", back_populates="assigned_tickets", foreign_keys=[assigned_to_id])
    messages = relationship("TicketMessage", back_populates="ticket", cascade="all, delete-orphan", order_by="TicketMessage.created_at")
    audit_logs = relationship("AuditLog", back_populates="ticket", cascade="all, delete-orphan", order_by="AuditLog.timestamp.desc()")

    def __repr__(self):
        return f"<Ticket {self.ticket_number}: {self.title} status={self.status} priority={self.priority}>"
