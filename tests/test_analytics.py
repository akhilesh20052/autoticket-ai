import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_analytics_overview_authorized(client: AsyncClient, agent_headers: dict):
    res = await client.get("/api/v1/analytics/overview", headers=agent_headers)
    assert res.status_code == 200
    data = res.json()
    assert "metrics" in data
    assert "total_tickets" in data["metrics"]
    assert "category_distribution" in data
    assert "priority_distribution" in data
    assert "trends" in data
    assert "agent_performance" in data

@pytest.mark.asyncio
async def test_analytics_forbidden_for_customer(client: AsyncClient, customer_headers: dict):
    res = await client.get("/api/v1/analytics/overview", headers=customer_headers)
    assert res.status_code == 403
