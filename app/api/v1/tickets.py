from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, status, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_agent_or_admin
from app.models.user import User, UserRole
from app.models.ticket import TicketStatus, TicketPriority, TicketCategory
from app.schemas.ticket import (
    TicketCreate, TicketUpdate, TicketAssign,
    TicketResponse, TicketDetailResponse, TicketListResponse,
    CSATFeedbackRequest
)
from app.schemas.ai import AIToneReplyRequest
from app.schemas.message import MessageCreate, MessageResponse
from app.services.ticket_service import ticket_service
from app.services.ai_service import ai_service
from app.models.audit_log import AuditLog

router = APIRouter(prefix="/tickets", tags=["Tickets"])

@router.get("/export/csv")
async def export_tickets_csv(
    current_user: User = Depends(require_agent_or_admin),
    db: AsyncSession = Depends(get_db)
):
    """Export all tickets to CSV format for audit compliance or executive reporting."""
    csv_data = await ticket_service.export_tickets_csv(db)
    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=autoticket_support_export.csv"}
    )

@router.post("", response_model=TicketResponse, status_code=status.HTTP_201_CREATED)
async def create_ticket(
    ticket_in: TicketCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Create a new support ticket.
    AI automatically categorizes the ticket, calculates sentiment, detects urgency,
    drafts a recommended agent response, and assigns it to an available agent.
    """
    return await ticket_service.create_ticket(db, ticket_in, customer=current_user)

@router.get("", response_model=TicketListResponse)
async def list_tickets(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    status: Optional[TicketStatus] = None,
    priority: Optional[TicketPriority] = None,
    category: Optional[TicketCategory] = None,
    assigned_to_id: Optional[int] = None,
    customer_id: Optional[int] = None,
    search: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    List tickets with extensive filtering, keyword search, and pagination.
    Customers see only their own tickets; Agents and Admins see all tickets.
    """
    # Restrict customer callers to their own tickets
    if current_user.role == UserRole.CUSTOMER:
        customer_id = current_user.id

    tickets, total = await ticket_service.list_tickets(
        db=db,
        skip=skip,
        limit=limit,
        status_filter=status,
        priority_filter=priority,
        category_filter=category,
        assigned_to_id=assigned_to_id,
        customer_id=customer_id,
        search=search
    )
    return TicketListResponse(
        total=total,
        tickets=[TicketResponse.model_validate(t) for t in tickets],
        skip=skip,
        limit=limit
    )

@router.get("/{ticket_id}", response_model=TicketDetailResponse)
async def get_ticket(
    ticket_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Fetch ticket details including conversation thread and audit history."""
    ticket = await ticket_service.get_ticket_by_id(db, ticket_id)
    if not ticket:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")

    if current_user.role == UserRole.CUSTOMER and ticket.customer_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    # Filter out internal notes for regular customers
    messages = ticket.messages
    if current_user.role == UserRole.CUSTOMER:
        messages = [m for m in messages if not m.is_internal_note]

    resp = TicketDetailResponse.model_validate(ticket)
    resp.messages = [MessageResponse.model_validate(m) for m in messages]
    return resp

@router.patch("/{ticket_id}", response_model=TicketResponse)
async def update_ticket(
    ticket_id: int,
    ticket_update: TicketUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Update ticket status, priority, category, or assignment.
    Customers can only update status (e.g. mark closed). Agents/Admins can edit all fields.
    """
    ticket = await ticket_service.get_ticket_by_id(db, ticket_id)
    if not ticket:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")

    if current_user.role == UserRole.CUSTOMER:
        if ticket.customer_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
        # Customers can only close their own ticket
        if ticket_update.status and ticket_update.status not in [TicketStatus.CLOSED, TicketStatus.RESOLVED]:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Customers can only close or resolve tickets")
        ticket_update = TicketUpdate(status=ticket_update.status)

    updated_ticket = await ticket_service.update_ticket(db, ticket_id, ticket_update, actor=current_user)
    return TicketResponse.model_validate(updated_ticket)

@router.post("/{ticket_id}/assign", response_model=TicketResponse)
async def assign_ticket(
    ticket_id: int,
    assign_in: TicketAssign,
    current_user: User = Depends(require_agent_or_admin),
    db: AsyncSession = Depends(get_db)
):
    """Reassign ticket to another agent or unassign."""
    update_data = TicketUpdate(assigned_to_id=assign_in.assigned_to_id)
    updated_ticket = await ticket_service.update_ticket(db, ticket_id, update_data, actor=current_user)
    return TicketResponse.model_validate(updated_ticket)

@router.post("/{ticket_id}/messages", response_model=MessageResponse)
async def add_message(
    ticket_id: int,
    msg_in: MessageCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Add a customer reply or agent response / internal note."""
    ticket = await ticket_service.get_ticket_by_id(db, ticket_id)
    if not ticket:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")

    if current_user.role == UserRole.CUSTOMER:
        if ticket.customer_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
        if msg_in.is_internal_note:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Customers cannot create internal notes")

    msg = await ticket_service.add_message(
        db=db,
        ticket_id=ticket_id,
        content=msg_in.content,
        sender=current_user,
        is_internal_note=msg_in.is_internal_note
    )
    return MessageResponse.model_validate(msg)

@router.post("/{ticket_id}/re-analyze-ai", response_model=TicketResponse)
async def re_analyze_ai(
    ticket_id: int,
    current_user: User = Depends(require_agent_or_admin),
    db: AsyncSession = Depends(get_db)
):
    """Re-run AI classifier and suggested response generator for this ticket."""
    ticket = await ticket_service.get_ticket_by_id(db, ticket_id)
    if not ticket:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")

    analysis = await ai_service.analyze_ticket(
        title=ticket.title,
        description=ticket.description,
        customer_name=ticket.customer.full_name if ticket.customer else "Customer"
    )

    ticket.category = analysis.category
    ticket.priority = analysis.priority
    ticket.ai_confidence_score = analysis.confidence_score
    ticket.ai_sentiment = analysis.sentiment
    ticket.ai_sentiment_score = analysis.sentiment_score
    ticket.ai_urgency_score = analysis.urgency_score
    ticket.ai_suggested_response = analysis.suggested_response
    ticket.ai_summary = analysis.summary
    ticket.ai_detected_tags = analysis.tags
    ticket.ai_estimated_resolution_hours = analysis.estimated_resolution_hours

    audit = AuditLog(
        ticket_id=ticket.id,
        actor_id=current_user.id,
        action="ai_reanalyzed",
        details=f"AI analysis re-triggered by {current_user.full_name}. Updated category to {analysis.category.value}, priority to {analysis.priority.value}."
    )
    db.add(audit)
    await db.commit()

    return TicketResponse.model_validate(ticket)

@router.post("/{ticket_id}/csat", response_model=TicketResponse)
async def submit_csat_rating(
    ticket_id: int,
    csat_in: CSATFeedbackRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Submit a 1-to-5 star CSAT rating and feedback for a resolved ticket."""
    updated = await ticket_service.submit_csat(
        db=db,
        ticket_id=ticket_id,
        rating=csat_in.rating,
        feedback=csat_in.feedback,
        customer=current_user
    )
    return TicketResponse.model_validate(updated)

@router.post("/{ticket_id}/ai-tone-reply")
async def generate_toned_reply(
    ticket_id: int,
    tone_in: AIToneReplyRequest,
    current_user: User = Depends(require_agent_or_admin),
    db: AsyncSession = Depends(get_db)
):
    """Regenerate AI suggested response with a specific tone (empathetic, technical, executive, concise)."""
    suggested_reply = await ticket_service.generate_toned_reply(
        db=db,
        ticket_id=ticket_id,
        tone=tone_in.tone
    )
    return {
        "ticket_id": ticket_id,
        "tone": tone_in.tone,
        "suggested_response": suggested_reply
    }
