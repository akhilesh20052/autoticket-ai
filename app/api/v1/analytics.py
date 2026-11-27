from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.dependencies import require_agent_or_admin
from app.models.user import User
from app.schemas.analytics import AnalyticsOverview
from app.services.analytics_service import analytics_service

router = APIRouter(prefix="/analytics", tags=["Analytics"])

@router.get("/overview", response_model=AnalyticsOverview)
async def get_analytics_overview(
    current_user: User = Depends(require_agent_or_admin),
    db: AsyncSession = Depends(get_db)
):
    """Real-time ticket volume, resolution SLA times, sentiment metrics, and agent performance."""
    return await analytics_service.get_overview(db)
