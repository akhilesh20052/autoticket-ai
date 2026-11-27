import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_create_ticket_with_auto_ai(client: AsyncClient, customer_headers: dict):
    payload = {
        "title": "Unrecognized charge of $49 on invoice",
        "description": "I noticed an unknown charge on my monthly bill. Could you check the details and issue a refund if invalid?",
        "auto_ai_enrich": True
    }
    res = await client.post("/api/v1/tickets", json=payload, headers=customer_headers)
    assert res.status_code == 201
    data = res.json()
    assert data["ticket_number"].startswith("TICK-")
    assert data["category"] == "billing"
    assert data["ai_confidence_score"] > 0
    assert data["ai_suggested_response"] is not None
    assert data["status"] == "open"

@pytest.mark.asyncio
async def test_ticket_status_lifecycle_and_notes(
    client: AsyncClient,
    customer_headers: dict,
    agent_headers: dict
):
    # 1. Customer creates ticket
    create_res = await client.post(
        "/api/v1/tickets",
        json={"title": "Database connection drop", "description": "Postgres connection pool exhausted."},
        headers=customer_headers
    )
    assert create_res.status_code == 201
    ticket_id = create_res.json()["id"]

    # 2. Agent marks in progress
    update_res = await client.patch(
        f"/api/v1/tickets/{ticket_id}",
        json={"status": "in_progress"},
        headers=agent_headers
    )
    assert update_res.status_code == 200
    assert update_res.json()["status"] == "in_progress"

    # 3. Agent posts internal note
    note_res = await client.post(
        f"/api/v1/tickets/{ticket_id}/messages",
        json={"content": "Checked server logs: DB pool was increased to 30.", "is_internal_note": True},
        headers=agent_headers
    )
    assert note_res.status_code == 200

    # 4. Agent posts public response to customer
    reply_res = await client.post(
        f"/api/v1/tickets/{ticket_id}/messages",
        json={"content": "We have increased your database connection limit. Please try again.", "is_internal_note": False},
        headers=agent_headers
    )
    assert reply_res.status_code == 200

    # 5. Customer checks ticket: internal note must be hidden!
    cust_view = await client.get(f"/api/v1/tickets/{ticket_id}", headers=customer_headers)
    assert cust_view.status_code == 200
    messages = cust_view.json()["messages"]
    assert len(messages) == 1
    assert not messages[0]["is_internal_note"]

    # 6. Agent checks ticket: internal note is visible!
    agent_view = await client.get(f"/api/v1/tickets/{ticket_id}", headers=agent_headers)
    assert agent_view.status_code == 200
    agent_messages = agent_view.json()["messages"]
    assert len(agent_messages) == 2

    # 7. Agent resolves ticket
    resolve_res = await client.patch(
        f"/api/v1/tickets/{ticket_id}",
        json={"status": "resolved"},
        headers=agent_headers
    )
    assert resolve_res.status_code == 200

    # 8. Customer submits 5-star CSAT rating
    csat_res = await client.post(
        f"/api/v1/tickets/{ticket_id}/csat",
        json={"rating": 5, "feedback": "Fast resolution, great support!"},
        headers=customer_headers
    )
    assert csat_res.status_code == 200
    assert csat_res.json()["csat_rating"] == 5

    # 9. Agent generates technical tone AI response
    tone_res = await client.post(
        f"/api/v1/tickets/{ticket_id}/ai-tone-reply",
        json={"tone": "technical"},
        headers=agent_headers
    )
    assert tone_res.status_code == 200
    assert "technical" in tone_res.json()["tone"]

    # 10. Agent exports tickets to CSV
    csv_res = await client.get("/api/v1/tickets/export/csv", headers=agent_headers)
    assert csv_res.status_code == 200
    assert "Ticket ID" in csv_res.text
