import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_register_user(client: AsyncClient):
    payload = {
        "email": "brand_new_user@example.com",
        "full_name": "Brand New",
        "password": "SecurePassword123!",
        "role": "customer"
    }
    response = await client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["email"] == "brand_new_user@example.com"
    assert data["role"] == "customer"
    assert "id" in data

@pytest.mark.asyncio
async def test_duplicate_email_registration(client: AsyncClient):
    payload = {
        "email": "duplicate@example.com",
        "full_name": "First User",
        "password": "Password123!",
        "role": "customer"
    }
    res1 = await client.post("/api/v1/auth/register", json=payload)
    assert res1.status_code == 201

    res2 = await client.post("/api/v1/auth/register", json=payload)
    assert res2.status_code == 400
    assert "already exists" in res2.json()["detail"]

@pytest.mark.asyncio
async def test_login_success_and_me(client: AsyncClient):
    # Register
    user_payload = {
        "email": "login_test@example.com",
        "full_name": "Login Tester",
        "password": "MySecretPassword123!",
        "role": "customer"
    }
    await client.post("/api/v1/auth/register", json=user_payload)

    # Login
    login_payload = {
        "email": "login_test@example.com",
        "password": "MySecretPassword123!"
    }
    login_res = await client.post("/api/v1/auth/login", json=login_payload)
    assert login_res.status_code == 200
    token_data = login_res.json()
    assert "access_token" in token_data
    token = token_data["access_token"]

    # Verify /me endpoint
    me_res = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "login_test@example.com"

@pytest.mark.asyncio
async def test_login_invalid_password(client: AsyncClient):
    login_payload = {
        "email": "non_existent@example.com",
        "password": "WrongPassword!"
    }
    res = await client.post("/api/v1/auth/login", json=login_payload)
    assert res.status_code == 401
