from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict
from app.models.message import SenderType
from app.schemas.user import UserResponse

class MessageBase(BaseModel):
    content: str
    is_internal_note: bool = False

class MessageCreate(MessageBase):
    pass

class MessageResponse(MessageBase):
    id: int
    ticket_id: int
    sender_id: Optional[int] = None
    sender_type: SenderType
    created_at: datetime
    sender: Optional[UserResponse] = None

    model_config = ConfigDict(from_attributes=True)
