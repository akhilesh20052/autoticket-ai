from datetime import datetime, timezone
import enum
from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, ForeignKey, Enum
from sqlalchemy.orm import relationship
from app.core.database import Base

class SenderType(str, enum.Enum):
    CUSTOMER = "customer"
    AGENT = "agent"
    AI_BOT = "ai_bot"

class TicketMessage(Base):
    __tablename__ = "ticket_messages"

    id = Column(Integer, primary_key=True, index=True)
    ticket_id = Column(Integer, ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True)
    sender_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True)  # Null if AI
    sender_type = Column(Enum(SenderType), default=SenderType.CUSTOMER, nullable=False)
    content = Column(Text, nullable=False)
    is_internal_note = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    ticket = relationship("Ticket", back_populates="messages")
    sender = relationship("User", back_populates="messages")

    def __repr__(self):
        return f"<TicketMessage id={self.id} ticket_id={self.ticket_id} type={self.sender_type}>"
