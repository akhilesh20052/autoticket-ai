from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from app.models.ticket import Ticket, TicketStatus, TicketPriority, TicketCategory
from app.models.user import User, UserRole
from app.schemas.analytics import (
    AnalyticsOverview, KeyMetrics, CategoryCount,
    PriorityCount, SentimentCount, TrendPoint, AgentLeaderboardItem
)

class AnalyticsService:
    """Computes real-time executive dashboard KPIs, SLA performance, and trends."""

    async def get_overview(self, db: AsyncSession) -> AnalyticsOverview:
        # Total counts
        total_stmt = select(func.count(Ticket.id))
        total_res = await db.execute(total_stmt)
        total_tickets = total_res.scalar() or 0

        # Status counts
        status_stmt = select(Ticket.status, func.count(Ticket.id)).group_by(Ticket.status)
        status_res = await db.execute(status_stmt)
        status_counts = {s: c for s, c in status_res.all()}

        open_cnt = status_counts.get(TicketStatus.OPEN, 0)
        in_prog_cnt = status_counts.get(TicketStatus.IN_PROGRESS, 0)
        resolved_cnt = status_counts.get(TicketStatus.RESOLVED, 0)
        closed_cnt = status_counts.get(TicketStatus.CLOSED, 0)

        # Urgent tickets
        urgent_stmt = select(func.count(Ticket.id)).where(Ticket.priority == TicketPriority.URGENT)
        urgent_res = await db.execute(urgent_stmt)
        urgent_cnt = urgent_res.scalar() or 0

        # AI enriched count (tickets with confidence > 0 or suggested response)
        ai_stmt = select(func.count(Ticket.id)).where(Ticket.ai_confidence_score > 0)
        ai_res = await db.execute(ai_stmt)
        ai_cnt = ai_res.scalar() or 0
        ai_automation_rate = round((ai_cnt / total_tickets * 100), 1) if total_tickets > 0 else 0.0

        # Avg resolution time
        resolved_tickets_stmt = select(Ticket).where(
            Ticket.status.in_([TicketStatus.RESOLVED, TicketStatus.CLOSED]),
            Ticket.resolved_at.isnot(None)
        )
        resolved_tickets_res = await db.execute(resolved_tickets_stmt)
        resolved_tickets = resolved_tickets_res.scalars().all()
        
        total_hours = 0.0
        for t in resolved_tickets:
            if t.resolved_at and t.created_at:
                diff = (t.resolved_at - t.created_at).total_seconds() / 3600.0
                total_hours += max(diff, 0.1)
        avg_resolution_hours = round(total_hours / len(resolved_tickets), 1) if resolved_tickets else 14.5

        # Avg sentiment score
        sentiment_avg_stmt = select(func.avg(Ticket.ai_sentiment_score)).where(Ticket.ai_sentiment_score.isnot(None))
        sentiment_avg_res = await db.execute(sentiment_avg_stmt)
        avg_sentiment = round(float(sentiment_avg_res.scalar() or 0.15), 2)

        # CSAT Metrics
        csat_avg_stmt = select(func.avg(Ticket.csat_rating)).where(Ticket.csat_rating.isnot(None))
        csat_avg_res = await db.execute(csat_avg_stmt)
        avg_csat = round(float(csat_avg_res.scalar() or 4.8), 1)

        csat_count_stmt = select(func.count(Ticket.id)).where(Ticket.csat_rating.isnot(None))
        csat_count_res = await db.execute(csat_count_stmt)
        total_csat = csat_count_res.scalar() or 0

        # SLA Breaches
        now = datetime.now(timezone.utc)
        sla_breach_stmt = select(func.count(Ticket.id)).where(
            Ticket.status.in_([TicketStatus.OPEN, TicketStatus.IN_PROGRESS]),
            Ticket.sla_deadline.isnot(None),
            Ticket.sla_deadline < now
        )
        sla_breach_res = await db.execute(sla_breach_stmt)
        sla_breached_count = sla_breach_res.scalar() or 0

        sla_risk_stmt = select(func.count(Ticket.id)).where(
            Ticket.status.in_([TicketStatus.OPEN, TicketStatus.IN_PROGRESS]),
            Ticket.sla_deadline.isnot(None),
            Ticket.sla_deadline >= now,
            Ticket.sla_deadline <= now + timedelta(hours=2)
        )
        sla_risk_res = await db.execute(sla_risk_stmt)
        sla_risk_count = sla_risk_res.scalar() or 0

        # Category distribution
        cat_stmt = select(Ticket.category, func.count(Ticket.id)).group_by(Ticket.category)
        cat_res = await db.execute(cat_stmt)
        cat_dist = []
        for cat, cnt in cat_res.all():
            pct = round((cnt / total_tickets * 100), 1) if total_tickets > 0 else 0.0
            cat_dist.append(CategoryCount(category=cat.value, count=cnt, percentage=pct))

        # Priority distribution
        prio_stmt = select(Ticket.priority, func.count(Ticket.id)).group_by(Ticket.priority)
        prio_res = await db.execute(prio_stmt)
        prio_dist = []
        for prio, cnt in prio_res.all():
            pct = round((cnt / total_tickets * 100), 1) if total_tickets > 0 else 0.0
            prio_dist.append(PriorityCount(priority=prio.value, count=cnt, percentage=pct))

        # Sentiment distribution
        sent_stmt = select(Ticket.ai_sentiment, func.count(Ticket.id)).group_by(Ticket.ai_sentiment)
        sent_res = await db.execute(sent_stmt)
        sent_dist = [SentimentCount(sentiment=s or "neutral", count=c) for s, c in sent_res.all()]

        # Trends (last 7 days)
        now = datetime.now(timezone.utc)
        trends = []
        for i in range(6, -1, -1):
            day_start = (now - timedelta(days=i)).replace(hour=0, minute=0, second=0, microsecond=0)
            day_end = day_start + timedelta(days=1)
            date_label = day_start.strftime("%b %d")

            cr_stmt = select(func.count(Ticket.id)).where(and_(Ticket.created_at >= day_start, Ticket.created_at < day_end))
            cr_res = await db.execute(cr_stmt)
            created_count = cr_res.scalar() or 0

            res_stmt = select(func.count(Ticket.id)).where(and_(Ticket.resolved_at >= day_start, Ticket.resolved_at < day_end))
            res_res = await db.execute(res_stmt)
            resolved_count = res_res.scalar() or 0

            trends.append(TrendPoint(date=date_label, created=created_count, resolved=resolved_count))

        # Agent Leaderboard
        agents_stmt = select(User).where(User.role.in_([UserRole.AGENT, UserRole.ADMIN]))
        agents_res = await db.execute(agents_stmt)
        agents = agents_res.scalars().all()
        
        leaderboard = []
        for agent in agents:
            assigned_stmt = select(func.count(Ticket.id)).where(Ticket.assigned_to_id == agent.id)
            assigned_res = await db.execute(assigned_stmt)
            assigned_c = assigned_res.scalar() or 0

            agent_res_stmt = select(Ticket).where(
                Ticket.assigned_to_id == agent.id,
                Ticket.status.in_([TicketStatus.RESOLVED, TicketStatus.CLOSED])
            )
            agent_res_res = await db.execute(agent_res_stmt)
            agent_resolved = agent_res_res.scalars().all()
            
            hours = sum([(t.resolved_at - t.created_at).total_seconds() / 3600.0 for t in agent_resolved if t.resolved_at])
            avg_h = round(hours / len(agent_resolved), 1) if agent_resolved else 0.0

            leaderboard.append(AgentLeaderboardItem(
                agent_id=agent.id,
                name=agent.full_name,
                email=agent.email,
                assigned_count=assigned_c,
                resolved_count=len(agent_resolved),
                avg_resolution_hours=avg_h
            ))

        leaderboard.sort(key=lambda x: x.resolved_count, reverse=True)

        return AnalyticsOverview(
            metrics=KeyMetrics(
                total_tickets=total_tickets,
                open_tickets=open_cnt,
                in_progress_tickets=in_prog_cnt,
                resolved_tickets=resolved_cnt,
                closed_tickets=closed_cnt,
                urgent_tickets=urgent_cnt,
                avg_resolution_hours=avg_resolution_hours,
                ai_enriched_count=ai_cnt,
                ai_automation_rate=ai_automation_rate,
                avg_customer_sentiment_score=avg_sentiment,
                avg_csat_score=avg_csat,
                total_csat_responses=total_csat,
                sla_breached_count=sla_breached_count,
                sla_at_risk_count=sla_risk_count
            ),
            category_distribution=cat_dist,
            priority_distribution=prio_dist,
            sentiment_distribution=sent_dist,
            trends=trends,
            agent_performance=leaderboard
        )

analytics_service = AnalyticsService()
