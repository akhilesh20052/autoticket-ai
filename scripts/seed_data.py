import asyncio
from datetime import datetime, timezone, timedelta
import random
import sys
import os

# Ensure project root is in sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import init_db, AsyncSessionLocal
from app.models.user import User, UserRole
from app.models.ticket import Ticket, TicketStatus, TicketPriority, TicketCategory
from app.models.message import TicketMessage, SenderType
from app.models.audit_log import AuditLog
from app.core.security import get_password_hash
from app.services.ai_service import ai_service
from sqlalchemy import select

DEMO_USERS = [
    {
        "email": "admin@autoticket.ai",
        "full_name": "Alexander Hayes (Chief Admin)",
        "password": "AdminPassword123!",
        "role": UserRole.ADMIN
    },
    {
        "email": "sarah.agent@autoticket.ai",
        "full_name": "Sarah Agent (Billing Lead)",
        "password": "AgentPassword123!",
        "role": UserRole.AGENT
    },
    {
        "email": "david.dev@autoticket.ai",
        "full_name": "David Chen (Senior SRE)",
        "password": "AgentPassword123!",
        "role": UserRole.AGENT
    },
    {
        "email": "elena.tier1@autoticket.ai",
        "full_name": "Elena Rostova (Support Specialist)",
        "password": "AgentPassword123!",
        "role": UserRole.AGENT
    },
    {
        "email": "michael.customer@acme.com",
        "full_name": "Michael Customer (Acme Corp)",
        "password": "CustomerPassword123!",
        "role": UserRole.CUSTOMER
    },
    {
        "email": "jessica.cto@fintech.io",
        "full_name": "Jessica Taylor (Fintech IO)",
        "password": "CustomerPassword123!",
        "role": UserRole.CUSTOMER
    },
    {
        "email": "robert.eng@cloudscale.net",
        "full_name": "Robert Vance (CloudScale)",
        "password": "CustomerPassword123!",
        "role": UserRole.CUSTOMER
    }
]

SAMPLE_TICKETS = [
    {
        "title": "Double billed $299 for annual Enterprise tier upgrade",
        "description": "Hello, our finance department noticed two identical charges of $299 on our corporate Mastercard yesterday (Invoice #INV-9821 and #INV-9822). We only intended to renew our single workspace. Please void or refund the duplicate invoice as soon as possible.",
        "category": TicketCategory.BILLING,
        "priority": TicketPriority.HIGH,
        "status": TicketStatus.IN_PROGRESS,
        "days_ago": 1,
        "resolved": False
    },
    {
        "title": "Production API throwing 504 Gateway Timeout on /v2/transactions",
        "description": "CRITICAL EMERGENCY: Starting at 02:15 UTC, our payment processing workers are timing out calling your production transactions endpoint. Over 400 customer transactions are currently stuck in pending state. Our server latency spiked from 45ms to over 30,000ms. Please check database read replicas immediately!",
        "category": TicketCategory.TECHNICAL,
        "priority": TicketPriority.URGENT,
        "status": TicketStatus.OPEN,
        "days_ago": 0,
        "resolved": False
    },
    {
        "title": "Locked out of admin account due to lost 2FA phone device",
        "description": "I recently switched phones and unfortunately lost access to my Google Authenticator app without saving my offline backup codes. I am the primary billing admin on our organization account and cannot authorize our team invitations.",
        "category": TicketCategory.ACCOUNT,
        "priority": TicketPriority.HIGH,
        "status": TicketStatus.IN_PROGRESS,
        "days_ago": 2,
        "resolved": False
    },
    {
        "title": "CSV Export button on Analytics Dashboard crashes with JavaScript error",
        "description": "Whenever we select a custom date range greater than 90 days and click 'Export to CSV', the table freezes and the browser console throws: Uncaught TypeError: Cannot read properties of undefined (reading 'map') at bundle.min.js:142.",
        "category": TicketCategory.BUG,
        "priority": TicketPriority.MEDIUM,
        "status": TicketStatus.OPEN,
        "days_ago": 3,
        "resolved": False
    },
    {
        "title": "Request for Webhook HMAC signature verification in v2 API",
        "description": "Our security compliance audit requires all external webhook payloads to include an HMAC-SHA256 signature header (e.g. X-Webhook-Signature) so we can verify authenticity before processing. Is this supported or planned on your roadmap?",
        "category": TicketCategory.FEATURE_REQUEST,
        "priority": TicketPriority.LOW,
        "status": TicketStatus.RESOLVED,
        "days_ago": 5,
        "resolved": True
    },
    {
        "title": "Need updated W-9 tax form for vendor onboarding",
        "description": "Hi team, our accounts payable department requires an updated 2026 Form W-9 before we can release payment for purchase order PO-88190. Could you please send over a signed PDF copy?",
        "category": TicketCategory.BILLING,
        "priority": TicketPriority.LOW,
        "status": TicketStatus.RESOLVED,
        "days_ago": 6,
        "resolved": True
    },
    {
        "title": "Intermittent SSL Handshake drops when connecting from AWS us-east-1",
        "description": "Our microservices running in AWS us-east-1 VPC are intermittently seeing SSL: CERTIFICATE_VERIFY_FAILED drops when communicating over TLS 1.3 to your API gateway. Error rate is roughly 1.8% during peak hours.",
        "category": TicketCategory.TECHNICAL,
        "priority": TicketPriority.HIGH,
        "status": TicketStatus.RESOLVED,
        "days_ago": 4,
        "resolved": True
    },
    {
        "title": "Dark Mode contrast issues in Code Editor view",
        "description": "In dark mode, comments written in light gray (#64748b) against the dark slate background fail WCAG AA accessibility standards. Could you boost the contrast ratio for syntax highlights?",
        "category": TicketCategory.FEATURE_REQUEST,
        "priority": TicketPriority.LOW,
        "status": TicketStatus.CLOSED,
        "days_ago": 7,
        "resolved": True
    }
]

async def seed():
    print("🌱 Initializing Database tables...")
    await init_db()

    async with AsyncSessionLocal() as session:
        print("👥 Seeding Users and Support Agents...")
        user_map = {}
        for u_data in DEMO_USERS:
            res = await session.execute(select(User).where(User.email == u_data["email"]))
            existing = res.scalar_one_or_none()
            if not existing:
                user = User(
                    email=u_data["email"],
                    full_name=u_data["full_name"],
                    hashed_password=get_password_hash(u_data["password"]),
                    role=u_data["role"],
                    is_active=True
                )
                session.add(user)
                await session.flush()
                user_map[u_data["email"]] = user
            else:
                user_map[u_data["email"]] = existing

        await session.commit()

        agents = [u for u in user_map.values() if u.role in [UserRole.AGENT, UserRole.ADMIN]]
        customers = [u for u in user_map.values() if u.role == UserRole.CUSTOMER]

        print("🎫 Seeding Tickets with AI Triage Telemetry...")
        ticket_count_res = await session.execute(select(Ticket.id))
        existing_tickets = ticket_count_res.scalars().all()
        if len(existing_tickets) >= len(SAMPLE_TICKETS):
            print("✅ Tickets already seeded. Skipping ticket generation.")
            return

        now = datetime.now(timezone.utc)

        for i, t_info in enumerate(SAMPLE_TICKETS, start=1):
            ticket_num = f"TICK-{1000 + i}"
            customer = random.choice(customers)
            assigned_agent = random.choice(agents) if t_info["status"] != TicketStatus.OPEN else None

            created_time = now - timedelta(days=t_info["days_ago"], hours=random.randint(1, 10))
            resolved_time = (created_time + timedelta(hours=random.randint(2, 18))) if t_info["resolved"] else None

            # Run AI Analysis
            analysis = await ai_service.analyze_ticket(
                title=t_info["title"],
                description=t_info["description"],
                customer_name=customer.full_name
            )

            ticket = Ticket(
                ticket_number=ticket_num,
                title=t_info["title"],
                description=t_info["description"],
                category=t_info["category"],
                priority=t_info["priority"],
                status=t_info["status"],
                customer_id=customer.id,
                assigned_to_id=assigned_agent.id if assigned_agent else None,
                ai_confidence_score=analysis.confidence_score,
                ai_sentiment=analysis.sentiment,
                ai_sentiment_score=analysis.sentiment_score,
                ai_urgency_score=analysis.urgency_score,
                ai_suggested_response=analysis.suggested_response,
                ai_summary=analysis.summary,
                ai_detected_tags=analysis.tags,
                ai_estimated_resolution_hours=analysis.estimated_resolution_hours,
                created_at=created_time,
                updated_at=created_time + timedelta(minutes=45),
                resolved_at=resolved_time
            )
            session.add(ticket)
            await session.flush()

            # Seed conversation message
            agent_msg = TicketMessage(
                ticket_id=ticket.id,
                sender_id=assigned_agent.id if assigned_agent else None,
                sender_type=SenderType.AGENT if assigned_agent else SenderType.AI_BOT,
                content=f"Hello {customer.full_name},\n\nWe have received your ticket and our engineering triage team is actively investigating.",
                created_at=created_time + timedelta(minutes=15)
            )
            session.add(agent_msg)

            # Audit log
            audit = AuditLog(
                ticket_id=ticket.id,
                actor_id=customer.id,
                action="created",
                details=f"Ticket opened by {customer.full_name}. AI assigned category={ticket.category.value}, priority={ticket.priority.value}.",
                timestamp=created_time
            )
            session.add(audit)

        await session.commit()
        print("🎉 Seed data generation complete! Realistic support tickets are ready.")

if __name__ == "__main__":
    asyncio.run(seed())
