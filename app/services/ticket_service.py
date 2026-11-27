from datetime import datetime, timezone, timedelta
from typing import List, Optional, Tuple
import io
import csv
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, or_, desc
from sqlalchemy.orm import selectinload
from fastapi import HTTPException, status
import random

from app.models.ticket import Ticket, TicketStatus, TicketPriority, TicketCategory
from app.models.user import User, UserRole
from app.models.message import TicketMessage, SenderType
from app.models.audit_log import AuditLog
from app.schemas.ticket import TicketCreate, TicketUpdate
from app.services.ai_service import ai_service
from app.services.knowledge_base import search_knowledge_base
from app.core.websocket_manager import ws_manager

class TicketService:
    """Enterprise-grade Ticket Lifecycle, State Machine, Auto-Assignment, and Audit Logging."""

    def _calculate_sla_deadline(self, priority: TicketPriority, start_time: datetime) -> datetime:
        """Determines target SLA completion window based on priority level."""
        hours_map = {
            TicketPriority.URGENT: 2,
            TicketPriority.HIGH: 6,
            TicketPriority.MEDIUM: 24,
            TicketPriority.LOW: 48
        }
        hours = hours_map.get(priority, 24)
        return start_time + timedelta(hours=hours)

    async def _generate_ticket_number(self, db: AsyncSession) -> str:
        """Generates sequential, user-friendly ticket numbers like TICK-1042."""
        count_query = select(func.count(Ticket.id))
        result = await db.execute(count_query)
        total = result.scalar() or 0
        return f"TICK-{1000 + total + 1}"

    async def _auto_assign_agent(self, db: AsyncSession, category: TicketCategory) -> Optional[int]:
        """Intelligently routes and auto-assigns tickets to the agent with the lowest active workload."""
        agents_query = select(User).where(User.role.in_([UserRole.AGENT, UserRole.ADMIN]), User.is_active == True)
        agents_res = await db.execute(agents_query)
        agents = agents_res.scalars().all()
        if not agents:
            return None

        # Find agent with minimum open/in_progress tickets
        agent_workloads = []
        for agent in agents:
            wl_query = select(func.count(Ticket.id)).where(
                Ticket.assigned_to_id == agent.id,
                Ticket.status.in_([TicketStatus.OPEN, TicketStatus.IN_PROGRESS])
            )
            wl_res = await db.execute(wl_query)
            count = wl_res.scalar() or 0
            agent_workloads.append((count, agent.id))

        agent_workloads.sort(key=lambda x: x[0])
        return agent_workloads[0][1]

    async def create_ticket(
        self,
        db: AsyncSession,
        ticket_in: TicketCreate,
        customer: User
    ) -> Ticket:
        """Creates a new ticket, optionally enriched with AI classification and auto-assignment."""
        ticket_num = await self._generate_ticket_number(db)
        
        category = ticket_in.category or TicketCategory.GENERAL
        priority = ticket_in.priority or TicketPriority.MEDIUM
        
        confidence_score = 0.0
        sentiment = "neutral"
        sentiment_score = 0.0
        urgency_score = 5.0
        suggested_response = None
        summary = ticket_in.title
        tags = []
        est_hours = 24.0

        if ticket_in.auto_ai_enrich:
            ai_result = await ai_service.analyze_ticket(
                title=ticket_in.title,
                description=ticket_in.description,
                customer_name=customer.full_name
            )
            # Apply AI findings if user didn't explicitly override
            if not ticket_in.category:
                category = ai_result.category
            if not ticket_in.priority:
                priority = ai_result.priority
                
            confidence_score = ai_result.confidence_score
            sentiment = ai_result.sentiment
            sentiment_score = ai_result.sentiment_score
            urgency_score = ai_result.urgency_score
            suggested_response = ai_result.suggested_response
            summary = ai_result.summary
            tags = ai_result.tags
            est_hours = ai_result.estimated_resolution_hours

        # Intelligent Auto-Assignment
        assigned_agent_id = await self._auto_assign_agent(db, category)

        now = datetime.now(timezone.utc)
        sla_deadline = self._calculate_sla_deadline(priority, now)

        ticket = Ticket(
            ticket_number=ticket_num,
            title=ticket_in.title.strip(),
            description=ticket_in.description.strip(),
            category=category,
            priority=priority,
            status=TicketStatus.OPEN,
            customer_id=customer.id,
            assigned_to_id=assigned_agent_id,
            ai_confidence_score=confidence_score,
            ai_sentiment=sentiment,
            ai_sentiment_score=sentiment_score,
            ai_urgency_score=urgency_score,
            ai_suggested_response=suggested_response,
            ai_summary=summary,
            ai_detected_tags=tags,
            ai_estimated_resolution_hours=est_hours,
            sla_deadline=sla_deadline,
            is_sla_breached=False
        )
        db.add(ticket)
        await db.commit()
        await db.refresh(ticket)

        # Audit Log: Ticket Created
        audit = AuditLog(
            ticket_id=ticket.id,
            actor_id=customer.id,
            action="created",
            details=f"Ticket created by {customer.full_name}. AI assigned category={category.value}, priority={priority.value} (urgency {urgency_score}/10, sentiment {sentiment})."
        )
        db.add(audit)
        await db.commit()

        # Broadcast live event
        await ws_manager.broadcast("ticket_created", {
            "id": ticket.id,
            "ticket_number": ticket.ticket_number,
            "title": ticket.title,
            "category": ticket.category.value,
            "priority": ticket.priority.value,
            "status": ticket.status.value,
            "customer_name": customer.full_name
        })

        return await self.get_ticket_by_id(db, ticket.id)

    async def get_ticket_by_id(self, db: AsyncSession, ticket_id: int) -> Optional[Ticket]:
        """Fetches a single ticket with full relations."""
        stmt = (
            select(Ticket)
            .options(
                selectinload(Ticket.customer),
                selectinload(Ticket.assigned_agent),
                selectinload(Ticket.messages).selectinload(TicketMessage.sender),
                selectinload(Ticket.audit_logs).selectinload(AuditLog.actor)
            )
            .where(Ticket.id == ticket_id)
        )
        res = await db.execute(stmt)
        return res.scalar_one_or_none()

    async def list_tickets(
        self,
        db: AsyncSession,
        skip: int = 0,
        limit: int = 50,
        status_filter: Optional[TicketStatus] = None,
        priority_filter: Optional[TicketPriority] = None,
        category_filter: Optional[TicketCategory] = None,
        assigned_to_id: Optional[int] = None,
        customer_id: Optional[int] = None,
        search: Optional[str] = None
    ) -> Tuple[List[Ticket], int]:
        """Lists tickets with rich multi-parameter filtering, search, and pagination."""
        query = select(Ticket).options(
            selectinload(Ticket.customer),
            selectinload(Ticket.assigned_agent)
        )

        if status_filter:
            query = query.where(Ticket.status == status_filter)
        if priority_filter:
            query = query.where(Ticket.priority == priority_filter)
        if category_filter:
            query = query.where(Ticket.category == category_filter)
        if assigned_to_id is not None:
            query = query.where(Ticket.assigned_to_id == assigned_to_id)
        if customer_id is not None:
            query = query.where(Ticket.customer_id == customer_id)
        if search:
            search_term = f"%{search.strip()}%"
            query = query.where(
                or_(
                    Ticket.title.ilike(search_term),
                    Ticket.description.ilike(search_term),
                    Ticket.ticket_number.ilike(search_term)
                )
            )

        # Count total
        count_stmt = select(func.count()).select_from(query.order_by(None).subquery())
        count_res = await db.execute(count_stmt)
        total = count_res.scalar() or 0

        # Execute paginated query
        query = query.order_by(desc(Ticket.created_at)).offset(skip).limit(limit)
        result = await db.execute(query)
        tickets = result.scalars().all()

        return tickets, total

    async def update_ticket(
        self,
        db: AsyncSession,
        ticket_id: int,
        ticket_update: TicketUpdate,
        actor: User
    ) -> Ticket:
        """Updates ticket fields, records audit logs, and handles state transitions."""
        ticket = await self.get_ticket_by_id(db, ticket_id)
        if not ticket:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")

        changes = []

        if ticket_update.title and ticket_update.title != ticket.title:
            changes.append(("title", ticket.title, ticket_update.title))
            ticket.title = ticket_update.title

        if ticket_update.description and ticket_update.description != ticket.description:
            ticket.description = ticket_update.description

        if ticket_update.category and ticket_update.category != ticket.category:
            changes.append(("category", ticket.category.value, ticket_update.category.value))
            ticket.category = ticket_update.category

        if ticket_update.priority and ticket_update.priority != ticket.priority:
            changes.append(("priority", ticket.priority.value, ticket_update.priority.value))
            ticket.priority = ticket_update.priority

        if ticket_update.status and ticket_update.status != ticket.status:
            old_status = ticket.status.value
            new_status = ticket_update.status.value
            changes.append(("status", old_status, new_status))
            ticket.status = ticket_update.status
            if ticket_update.status in [TicketStatus.RESOLVED, TicketStatus.CLOSED]:
                ticket.resolved_at = datetime.now(timezone.utc)
            elif ticket_update.status == TicketStatus.OPEN:
                ticket.resolved_at = None

        if ticket_update.assigned_to_id is not None and ticket_update.assigned_to_id != ticket.assigned_to_id:
            old_agent = str(ticket.assigned_to_id) if ticket.assigned_to_id else "Unassigned"
            changes.append(("assigned_agent", old_agent, str(ticket_update.assigned_to_id)))
            ticket.assigned_to_id = ticket_update.assigned_to_id

        ticket.updated_at = datetime.now(timezone.utc)
        await db.commit()

        # Record audit logs for each change
        for field, old_val, new_val in changes:
            audit = AuditLog(
                ticket_id=ticket.id,
                actor_id=actor.id,
                action=f"{field}_updated",
                old_value=str(old_val),
                new_value=str(new_val),
                details=f"{field.replace('_', ' ').capitalize()} changed by {actor.full_name}"
            )
            db.add(audit)
        await db.commit()

        # Broadcast update
        await ws_manager.broadcast("ticket_updated", {
            "id": ticket.id,
            "ticket_number": ticket.ticket_number,
            "status": ticket.status.value,
            "priority": ticket.priority.value,
            "updated_by": actor.full_name
        })

        return await self.get_ticket_by_id(db, ticket.id)

    async def add_message(
        self,
        db: AsyncSession,
        ticket_id: int,
        content: str,
        sender: User,
        is_internal_note: bool = False
    ) -> TicketMessage:
        """Adds a message or internal agent note to a ticket thread."""
        ticket = await self.get_ticket_by_id(db, ticket_id)
        if not ticket:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")

        sender_type = SenderType.CUSTOMER
        if sender.role in [UserRole.AGENT, UserRole.ADMIN]:
            sender_type = SenderType.AGENT

        msg = TicketMessage(
            ticket_id=ticket.id,
            sender_id=sender.id,
            sender_type=sender_type,
            content=content.strip(),
            is_internal_note=is_internal_note
        )
        db.add(msg)

        # If customer sends message on resolved ticket, reopen
        if sender.role == UserRole.CUSTOMER and ticket.status in [TicketStatus.RESOLVED, TicketStatus.CLOSED]:
            ticket.status = TicketStatus.IN_PROGRESS
            ticket.resolved_at = None
            audit = AuditLog(
                ticket_id=ticket.id,
                actor_id=sender.id,
                action="reopened",
                details=f"Ticket reopened by customer reply from {sender.full_name}"
            )
            db.add(audit)

        ticket.updated_at = datetime.now(timezone.utc)
        await db.commit()
        await db.refresh(msg)

        # Broadcast message
        await ws_manager.broadcast("message_added", {
            "ticket_id": ticket.id,
            "ticket_number": ticket.ticket_number,
            "sender_name": sender.full_name,
            "sender_type": sender_type.value,
            "is_internal_note": is_internal_note
        })

        return msg

    async def submit_csat(
        self,
        db: AsyncSession,
        ticket_id: int,
        rating: int,
        feedback: Optional[str],
        customer: User
    ) -> Ticket:
        """Submits customer satisfaction rating (1-5) and feedback for a resolved ticket."""
        ticket = await self.get_ticket_by_id(db, ticket_id)
        if not ticket:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")

        if ticket.customer_id != customer.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only ticket owner can submit CSAT rating")

        if ticket.status not in [TicketStatus.RESOLVED, TicketStatus.CLOSED]:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="CSAT ratings can only be submitted for resolved or closed tickets")

        ticket.csat_rating = rating
        ticket.csat_feedback = feedback.strip() if feedback else None
        ticket.csat_submitted_at = datetime.now(timezone.utc)
        ticket.updated_at = datetime.now(timezone.utc)

        audit = AuditLog(
            ticket_id=ticket.id,
            actor_id=customer.id,
            action="csat_submitted",
            details=f"Customer rated {rating}/5 stars. Feedback: '{feedback or 'None'}'"
        )
        db.add(audit)
        await db.commit()

        await ws_manager.broadcast("csat_rated", {
            "ticket_id": ticket.id,
            "ticket_number": ticket.ticket_number,
            "rating": rating,
            "customer_name": customer.full_name
        })

        return await self.get_ticket_by_id(db, ticket.id)

    async def generate_toned_reply(
        self,
        db: AsyncSession,
        ticket_id: int,
        tone: str
    ) -> str:
        """Regenerates AI reply in a chosen persona: empathetic, technical, executive, concise."""
        ticket = await self.get_ticket_by_id(db, ticket_id)
        if not ticket:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")

        customer_name = ticket.customer.full_name if ticket.customer else "Customer"
        kb_articles = search_knowledge_base(f"{ticket.title} {ticket.description}", ticket.category.value)
        kb_context = f"\n\nReference Guide ({kb_articles[0]['title']}):\n{kb_articles[0]['content']}" if kb_articles else ""

        reply = ai_service._generate_suggested_reply(
            customer_name=customer_name,
            title=ticket.title,
            category=ticket.category,
            sentiment=ticket.ai_sentiment or "neutral",
            priority=ticket.priority,
            kb_context=kb_context,
            tone=tone
        )
        ticket.ai_suggested_response = reply
        await db.commit()
        return reply

    async def export_tickets_csv(self, db: AsyncSession) -> str:
        """Exports all tickets to CSV formatted text."""
        tickets, _ = await self.list_tickets(db=db, limit=1000)
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "Ticket ID", "Number", "Title", "Category", "Priority", "Status",
            "Customer", "Assigned Agent", "Urgency (0-10)", "Sentiment", "CSAT Rating",
            "SLA Breached", "Created At", "Resolved At"
        ])

        for t in tickets:
            writer.writerow([
                t.id,
                t.ticket_number,
                t.title,
                t.category.value,
                t.priority.value,
                t.status.value,
                t.customer.full_name if t.customer else "N/A",
                t.assigned_agent.full_name if t.assigned_agent else "Unassigned",
                t.ai_urgency_score or 5.0,
                t.ai_sentiment or "neutral",
                t.csat_rating if t.csat_rating is not None else "Pending",
                "Yes" if t.is_sla_breached else "No",
                t.created_at.strftime("%Y-%m-%d %H:%M:%S") if t.created_at else "",
                t.resolved_at.strftime("%Y-%m-%d %H:%M:%S") if t.resolved_at else ""
            ])

        return output.getvalue()

ticket_service = TicketService()
