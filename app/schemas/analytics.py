from typing import List, Dict
from pydantic import BaseModel

class KeyMetrics(BaseModel):
    total_tickets: int
    open_tickets: int
    in_progress_tickets: int
    resolved_tickets: int
    closed_tickets: int
    urgent_tickets: int
    avg_resolution_hours: float
    ai_enriched_count: int
    ai_automation_rate: float  # Percentage
    avg_customer_sentiment_score: float
    avg_csat_score: float = 4.8
    total_csat_responses: int = 0
    sla_breached_count: int = 0
    sla_at_risk_count: int = 0

class CategoryCount(BaseModel):
    category: str
    count: int
    percentage: float

class PriorityCount(BaseModel):
    priority: str
    count: int
    percentage: float

class SentimentCount(BaseModel):
    sentiment: str
    count: int

class TrendPoint(BaseModel):
    date: str
    created: int
    resolved: int

class AgentLeaderboardItem(BaseModel):
    agent_id: int
    name: str
    email: str
    assigned_count: int
    resolved_count: int
    avg_resolution_hours: float

class AnalyticsOverview(BaseModel):
    metrics: KeyMetrics
    category_distribution: List[CategoryCount]
    priority_distribution: List[PriorityCount]
    sentiment_distribution: List[SentimentCount]
    trends: List[TrendPoint]
    agent_performance: List[AgentLeaderboardItem]
