import asyncio
import pytest
import pytest_asyncio
from typing import AsyncGenerator
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import Base, get_db
from app.core.config import settings
from app.models.user import User, UserRole
from app.core.security import get_password_hash, create_access_token
from app.main import app

TEST_DATABASE_URL = "sqlite+aiosqlite:///./test_support.db"

test_engine = create_async_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    future=True
)

TestAsyncSessionLocal = async_sessionmaker(
    bind=test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False
)

@pytest_asyncio.fixture(scope="session")
async def setup_test_db():
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    if os.path.exists("./test_support.db"):
        try:
            os.remove("./test_support.db")
        except Exception:
            pass

@pytest_asyncio.fixture
async def db_session(setup_test_db) -> AsyncGenerator[AsyncSession, None]:
    async with TestAsyncSessionLocal() as session:
        yield session

@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()

@pytest_asyncio.fixture
async def admin_user(db_session: AsyncSession) -> User:
    from sqlalchemy import select
    res = await db_session.execute(select(User).where(User.email == "test_admin@autoticket.ai"))
    existing = res.scalar_one_or_none()
    if existing:
        return existing
    user = User(
        email="test_admin@autoticket.ai",
        full_name="Test Admin",
        hashed_password=get_password_hash("Password123!"),
        role=UserRole.ADMIN,
        is_active=True
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user

@pytest_asyncio.fixture
async def agent_user(db_session: AsyncSession) -> User:
    from sqlalchemy import select
    res = await db_session.execute(select(User).where(User.email == "test_agent@autoticket.ai"))
    existing = res.scalar_one_or_none()
    if existing:
        return existing
    user = User(
        email="test_agent@autoticket.ai",
        full_name="Test Agent",
        hashed_password=get_password_hash("Password123!"),
        role=UserRole.AGENT,
        is_active=True
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user

@pytest_asyncio.fixture
async def customer_user(db_session: AsyncSession) -> User:
    from sqlalchemy import select
    res = await db_session.execute(select(User).where(User.email == "test_customer@acme.com"))
    existing = res.scalar_one_or_none()
    if existing:
        return existing
    user = User(
        email="test_customer@acme.com",
        full_name="Test Customer",
        hashed_password=get_password_hash("Password123!"),
        role=UserRole.CUSTOMER,
        is_active=True
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user

@pytest.fixture
def admin_headers(admin_user: User):
    token = create_access_token(admin_user.id)
    return {"Authorization": f"Bearer {token}"}

@pytest.fixture
def agent_headers(agent_user: User):
    token = create_access_token(agent_user.id)
    return {"Authorization": f"Bearer {token}"}

@pytest.fixture
def customer_headers(customer_user: User):
    token = create_access_token(customer_user.id)
    return {"Authorization": f"Bearer {token}"}
