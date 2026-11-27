import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
import os

from app.core.config import settings
from app.core.database import init_db, AsyncSessionLocal
from app.api.v1.router import api_v1_router
from app.models.user import User, UserRole
from app.core.security import get_password_hash
from sqlalchemy import select

# Configure structured logging
logging.basicConfig(
    level=logging.INFO if settings.DEBUG else logging.WARNING,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("autoticket")

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown events."""
    logger.info("Initializing AutoTicket AI Platform...")
    # Initialize database schemas
    await init_db()

    # Check if database has tickets, if not, auto-seed full demo data
    try:
        from app.models.ticket import Ticket
        from scripts.seed_data import seed
        async with AsyncSessionLocal() as session:
            t_res = await session.execute(select(Ticket).limit(1))
            if not t_res.scalar_one_or_none():
                logger.info("Fresh database detected. Auto-seeding initial demo tickets and agents...")
                await seed()
    except Exception as e:
        logger.warning(f"Auto-seed check: {e}")

    logger.info("System startup complete. Ready to triage tickets.")
    yield
    logger.info("Shutting down AutoTicket AI Platform.")

app = FastAPI(
    title=settings.PROJECT_NAME,
    description="""
# 🚀 AutoTicket AI — Customer Support & Intelligent Ticket Management System

Autonomous, AI-driven support triage platform engineered with **FastAPI**, **PostgreSQL**, **SQLAlchemy 2.0 Async**, and **Generative LLM Pipelines**.

### 🌟 Core Capabilities
- **Role-Based Authentication**: Secure JWT access & refresh tokens with RBAC (Customer, Agent, Administrator).
- **Autonomous Ticket Triage**: Category detection with confidence scores, SLA urgency classification, and customer sentiment analytics.
- **AI Co-Pilot Drafts**: Context-aware response generation grounded in a knowledge base.
- **Intelligent Workload Routing**: Auto-routes incoming tickets to support staff based on real-time agent availability.
- **Real-Time Telemetry**: Live WebSocket streams for collaborative ticket management and instant notifications.
- **Executive Analytics**: SLA resolution times, inbound trends, category distributions, and agent leaderboards.
    """,
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/api/v1/openapi.json"
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files & Jinja2 Templates
current_dir = os.path.dirname(os.path.abspath(__file__))
static_dir = os.path.join(current_dir, "static")
templates_dir = os.path.join(current_dir, "templates")

if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

templates = Jinja2Templates(directory=templates_dir)

# Mount API v1
app.include_router(api_v1_router, prefix=settings.API_V1_STR)

# Serve Web Dashboard
@app.get("/", response_class=HTMLResponse, include_in_schema=False)
@app.get("/dashboard", response_class=HTMLResponse, include_in_schema=False)
async def serve_dashboard(request: Request):
    """Renders the single-page application dashboard."""
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"project_name": settings.PROJECT_NAME}
    )

@app.get("/health", tags=["System"])
async def health_check():
    """System health check endpoint."""
    return {"status": "healthy", "version": "1.0.0", "environment": settings.ENVIRONMENT}
