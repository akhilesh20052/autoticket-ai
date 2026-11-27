import pytest
from app.services.ai_service import ai_service
from app.models.ticket import TicketCategory, TicketPriority

@pytest.mark.asyncio
async def test_ai_billing_classification():
    title = "Charged twice on invoice #9401"
    desc = "My credit card was charged $150 twice for the monthly subscription. Please issue a refund."
    result = await ai_service.analyze_ticket(title, desc, "John Doe")

    assert result.category == TicketCategory.BILLING
    assert result.confidence_score >= 0.70
    assert "refund" in [t.lower() for t in result.tags] or "billing" in [t.lower() for t in result.tags]
    assert len(result.suggested_response) > 50

@pytest.mark.asyncio
async def test_ai_urgent_outage_detection():
    title = "PRODUCTION SYSTEM DOWN EMERGENCY"
    desc = "All servers are throwing 500 errors and our entire database is unreachable immediately!"
    result = await ai_service.analyze_ticket(title, desc, "Alice")

    assert result.priority in [TicketPriority.URGENT, TicketPriority.HIGH]
    assert result.urgency_score >= 7.0
    assert result.sentiment in ["negative", "frustrated"]

@pytest.mark.asyncio
async def test_ai_account_2fa_classification():
    title = "Cannot sign in with 2FA authenticator"
    desc = "Lost my phone with the authenticator app and cannot receive 2fa otp codes."
    result = await ai_service.analyze_ticket(title, desc, "Sam")

    assert result.category == TicketCategory.ACCOUNT
    assert "password" in result.suggested_response.lower() or "2fa" in result.suggested_response.lower() or "verification" in result.suggested_response.lower()

@pytest.mark.asyncio
async def test_ai_deflection_query():
    title = "How do I request a refund for duplicate billing charge?"
    data = ai_service.deflect_query(title)
    assert len(data["recommended_articles"]) > 0
    assert data["recommended_articles"][0]["category"] == "billing"
    assert data["has_high_confidence_match"] is True
