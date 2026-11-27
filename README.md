# 🚀 AutoTicket AI — Intelligent Customer Support & Ticket Management Platform

![FastAPI](https://img.shields.io/badge/FastAPI-0.111+-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.12+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0%20Async-D71F00?style=for-the-badge&logo=sqlalchemy&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Enabled-2496ED?style=for-the-badge&logo=docker&logoColor=white)
![Pytest](https://img.shields.io/badge/Pytest-100%25%20Passing-0A9EDC?style=for-the-badge&logo=pytest&logoColor=white)

An enterprise-ready, AI-driven customer support and triage system designed to autonomously categorize inbound customer inquiries, detect urgency and customer frustration levels, prioritize tickets against SLAs, suggest context-aware agent responses grounded in a knowledge base, and intelligently route tickets to agents with real-time WebSocket telemetry.

---

## 🌟 Key Features

1. **Autonomous AI Classification & Intent Detection**:
   - Classifies inquiries into **Billing**, **Technical**, **Account Access**, **Bug Report**, **Feature Request**, or **General**.
   - Outputs a model confidence score (0% to 100%) and detected entity tags.
2. **Self-Service AI Ticket Deflection (RAG)**:
   - Live debounced search across Knowledge Base articles as the customer types.
   - Allows users to resolve issues immediately without filing tickets, reducing repetitive agent burden.
3. **Dynamic SLA Clocks & Breach Warning Engine**:
   - Dynamic SLA windows based on priority: `URGENT` (2h), `HIGH` (6h), `MEDIUM` (24h), `LOW` (48h).
   - Live countdown clocks with color-coded warning badges (`⏳ Remaining`, `⚠️ At Risk`, `🚨 Breached`).
4. **Customer Satisfaction (CSAT) Rating Loop**:
   - 1-to-5 star rating widget and feedback submission on resolved/closed tickets.
   - Aggregate CSAT score and distribution displayed on the executive dashboard.
5. **Multi-Tone AI Response Studio (Agent Co-Pilot)**:
   - Generates contextual draft replies with instant persona switching:
     - 🤝 **Empathetic**: Apologetic, reassuring, ideal for frustrated billing disputes.
     - 💻 **Technical**: Diagnostic steps, error logs, and root causes.
     - 👔 **Executive**: High-level formal commitments for corporate leadership.
     - ⚡ **Concise**: Quick, crisp 2-sentence resolution.
6. **1-Click Export to CSV & Printable Incident Reports**:
   - Direct CSV export of filtered ticket queues for auditing and executive reporting.
   - Printable incident summary view for post-mortem analysis.
7. **Intelligent Workload-Aware Routing**:
   - Automatically assigns tickets to the available agent with the lowest active workload.
8. **Real-Time WebSocket Synchronization**:
   - Live updates across browser sessions whenever tickets are created, updated, or replied to.
9. **Secure Authentication & Role-Based Access (RBAC)**:
   - JWT Access and Refresh Tokens with roles: `CUSTOMER`, `AGENT`, and `ADMIN`.

---

## 🏗️ Architecture

```mermaid
flowchart TD
    User([Customer / Agent / Admin]) -->|HTTPS / WSS| FastAPI[FastAPI Async Gateway]
    
    subgraph Core Engine
        FastAPI --> Auth[JWT & RBAC Security]
        FastAPI --> TicketSvc[Ticket Lifecycle Service]
        FastAPI --> WS[WebSocket Manager]
        FastAPI --> AnalyticsSvc[Analytics & SLA Service]
    end
    
    subgraph AI Intelligence Pipeline
        TicketSvc --> AIService[AI Triage Engine]
        AIService -->|Option 1: Cloud LLM| Gemini[Google Gemini / OpenAI API]
        AIService -->|Option 2: Local Heuristic NLP| LocalEngine[Sentiment Lexicon & Rule Classifier]
        AIService --> KB[(Knowledge Base Store)]
    end
    
    subgraph Persistence Layer
        TicketSvc --> DB[(PostgreSQL 16 / Async SQLite)]
        Auth --> DB
        AnalyticsSvc --> DB
    end

    WS -.->|Real-time Events| UI[Interactive Glassmorphic UI Dashboard]
```

---

## 📂 Project Structure

```
customer/
├── app/
│   ├── main.py                     # FastAPI application factory & lifespan
│   ├── core/
│   │   ├── config.py               # Settings & Pydantic environment validation
│   │   ├── database.py             # SQLAlchemy 2.0 async engine & sessionmaker
│   │   ├── security.py             # Bcrypt hashing & JWT token generation
│   │   ├── websocket_manager.py    # Real-time WebSocket event broadcaster
│   │   └── dependencies.py         # Auth & RBAC dependency injection
│   ├── models/                     # SQLAlchemy Models (User, Ticket, Message, AuditLog)
│   ├── schemas/                    # Pydantic v2 validation schemas
│   ├── services/
│   │   ├── ai_service.py           # Dual-mode AI classifier & suggested replies
│   │   ├── auth_service.py         # Registration & JWT authentication
│   │   ├── ticket_service.py       # CRUD, state machine, assignment & audit trails
│   │   ├── analytics_service.py    # KPI calculations & leaderboard metrics
│   │   └── knowledge_base.py       # Curated KB articles for RAG answers
│   ├── api/v1/                     # REST API Endpoints (Auth, Tickets, AI, Analytics, Users, WS)
│   ├── static/                     # Tailwind styling & reactive Alpine.js controller
│   └── templates/
│       └── index.html              # Modern Glassmorphic Single-Page Application
├── scripts/
│   └── seed_data.py                # Realistic demo data generator with AI triage
├── tests/                          # Comprehensive Pytest test suite (11/11 passing)
├── Dockerfile                      # Production Docker container
├── docker-compose.yml              # FastAPI + PostgreSQL 16 Compose setup
├── requirements.txt                # Python dependencies
├── run.py                          # Local Python runner
└── run.ps1                         # One-click Windows PowerShell runner
```

---

## ⚡ Quickstart Guide

### 1. Local Quickstart (Zero Configuration)
The system is pre-configured to run out of the box with zero external dependencies using async SQLite and the built-in Intelligent Heuristic AI Engine!

```powershell
# Navigate to directory
cd C:\Users\akhil\OneDrive\Desktop\customer

# Option A: One-click PowerShell script (creates venv, seeds DB, starts server)
.\run.ps1

# Option B: Manual startup
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python scripts\seed_data.py
.\.venv\Scripts\python run.py
```

Open your browser at:
- 🌐 **Dashboard UI**: [http://localhost:8000](http://localhost:8000)
- 📚 **Swagger Interactive Docs**: [http://localhost:8000/docs](http://localhost:8000/docs)
- 📖 **ReDoc Documentation**: [http://localhost:8000/redoc](http://localhost:8000/redoc)

---

### 2. Docker & PostgreSQL Setup

To run with **PostgreSQL 16** in Docker:

```bash
docker-compose up --build
```

---

## 👥 Demo Accounts (Pre-Seeded)

Switch between profiles with 1-click in the dashboard header or authenticate via API:

| Role | Email | Password | Permissions |
|---|---|---|---|
| **Administrator** | `admin@autoticket.ai` | `AdminPassword123!` | Full system access, all tickets, user management, analytics |
| **Support Agent** | `sarah.agent@autoticket.ai` | `AgentPassword123!` | Manage tickets, reassign, view internal notes, reply to customers |
| **Customer** | `michael.customer@acme.com` | `CustomerPassword123!` | Submit tickets, view conversation history, close own tickets |

---

## 🧠 AI Engine Architecture

The platform features a **Dual-Mode AI Architecture**:
1. **Cloud LLM Pipeline**: If `GEMINI_API_KEY` or `OPENAI_API_KEY` is provided in `.env`, the system executes structured JSON-schema prompts against Gemini 1.5 Flash / GPT-4o-mini.
2. **Local High-Fidelity Heuristic NLP Engine**: If running offline or without an API key, a sophisticated token frequency, sentiment lexicon, and regex intent engine executes seamlessly with 0ms latency. **The system NEVER breaks, even without an internet connection!**

### AI Diagnostics Features:
- **Category Scoring**: Multi-label token scoring across Billing, Account, Technical, Bug, and Feature Request domains.
- **Sentiment Meter**: Detects customer emotion (`positive`, `neutral`, `negative`, `frustrated`) with scores from `-1.0` to `+1.0`.
- **Urgency Meter**: Automatically assigns a score from `0` to `10` and elevates SLA priority to `URGENT` when system outages or billing disputes are reported.
- **Contextual Knowledge Grounding (RAG)**: Surfaces relevant policies (e.g. `KB-101: Refund and Billing Disputes Policy`) to draft human-like, empathetic response suggestions.

---

## 📡 REST API Reference

### Authentication
- `POST /api/v1/auth/register` — Register a new customer or agent account.
- `POST /api/v1/auth/login` — Authenticate and receive JWT access & refresh tokens.
- `POST /api/v1/auth/token` — OAuth2 compatible endpoint for Swagger UI login.
- `GET /api/v1/auth/me` — Retrieve the currently authenticated user profile.
- `POST /api/v1/auth/logout` — Invalidate session cookie.

### Ticket Management
- `POST /api/v1/tickets` — Create a support ticket (automatically categorized & prioritized by AI).
- `GET /api/v1/tickets` — List tickets with pagination, search, category, priority, and status filters.
- `GET /api/v1/tickets/{id}` — Retrieve full ticket details, conversation thread, and audit history.
- `PATCH /api/v1/tickets/{id}` — Update ticket status, priority, or assigned agent.
- `POST /api/v1/tickets/{id}/assign` — Assign or reassign ticket to a support staff member.
- `POST /api/v1/tickets/{id}/messages` — Post a public reply or internal staff note.
- `POST /api/v1/tickets/{id}/csat` — Submit customer satisfaction rating (1-5 stars) and feedback.
- `POST /api/v1/tickets/{id}/ai-tone-reply` — Regenerate AI response with custom tone (empathetic, technical, executive, concise).
- `GET /api/v1/tickets/export/csv` — Export ticket queue to CSV spreadsheet.
- `POST /api/v1/tickets/{id}/re-analyze-ai` — Force-refresh AI analysis and suggested draft.

### AI Engine Endpoints
- `POST /api/v1/ai/deflect` — Real-time self-service ticket deflection matching KB solutions.
- `POST /api/v1/ai/classify` — Classify text into category with confidence score.
- `POST /api/v1/ai/priority` — Detect urgency score, priority level, and customer sentiment.
- `POST /api/v1/ai/suggest-reply` — Generate an empathetic, knowledge-grounded response draft.
- `POST /api/v1/ai/analyze` — Run full multi-stage AI triage telemetry on raw text.

### Analytics & Telemetry
- `GET /api/v1/analytics/overview` — Real-time KPIs, SLA metrics, volume trends, and agent leaderboard.
- `WS /api/v1/ws/tickets` — WebSocket stream for real-time ticket creation, updates, and messaging.

---

## 🧪 Testing Suite

Run the comprehensive Pytest suite:

```powershell
cd C:\Users\akhil\OneDrive\Desktop\customer
.\.venv\Scripts\pytest -v
```

**Results:**
```
============================= test session starts =============================
tests/test_ai_service.py::test_ai_billing_classification PASSED          [  9%]
tests/test_ai_service.py::test_ai_urgent_outage_detection PASSED         [ 18%]
tests/test_ai_service.py::test_ai_account_2fa_classification PASSED      [ 27%]
tests/test_analytics.py::test_analytics_overview_authorized PASSED       [ 36%]
tests/test_analytics.py::test_analytics_forbidden_for_customer PASSED    [ 45%]
tests/test_auth.py::test_register_user PASSED                            [ 54%]
tests/test_auth.py::test_duplicate_email_registration PASSED             [ 63%]
tests/test_auth.py::test_login_success_and_me PASSED                     [ 72%]
tests/test_auth.py::test_login_invalid_password PASSED                   [ 81%]
tests/test_tickets.py::test_create_ticket_with_auto_ai PASSED            [ 90%]
tests/test_tickets.py::test_ticket_status_lifecycle_and_notes PASSED     [100%]

============================= 11 passed in 5.01s ==============================
```

---

## 💡 What Makes This Project Stand Out

1. **Production-Ready Clean Architecture**: Strict separation of concerns (Core, Models, Schemas, Services, API, UI).
2. **Dual-Mode AI Engine**: Works immediately out of the box with zero setup, with seamless plug-in for Gemini or OpenAI.
3. **Internal Staff Notes vs Public Replies**: Granular role-based message filtering prevents customers from ever seeing internal engineering notes.
4. **Audit Trail**: Every status change, assignment, and classification creates an immutable audit record.
5. **Real-Time WebSockets**: Collaborative ticket management with instant browser sync.
6. **Breathtaking UI**: Single-page application with dark mode, live charts, and AI Playground that will amaze anyone reviewing your portfolio!
