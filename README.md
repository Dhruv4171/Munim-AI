# Munim AI (मुनीम AI)

> **A privacy-first, intelligent personal finance assistant built specifically for the Indian financial context.**  
> Speaks **Hinglish, Hindi, and English**, understands **Lakhs & Crores**, and executes transactions safely through human-in-the-loop interactive cards.

---

## 🌟 Key Features

- **🗣️ Natural Multi-lingual Chat**: Speak to Munim naturally in **Hinglish** (*"sabzi 200"*, *"spent 450 on groceries"*), **Hindi** (Devanagari), or **English**.
- **🇮🇳 Indian Number & Currency Native**: Automatically recognizes Indian numerical units (`1k` = ₹1,000, `1 lakh / lac` = ₹100,000, `1 crore / cr` = ₹10,000,000) and stores all money as exact integer **paise** to eliminate floating-point calculation errors.
- **🛡️ Two-Phase Safety ("Propose & Confirm")**: Munim *never* silently writes or deletes data. Transactions, budgets, and goals are staged in `pending_actions` and presented as an interactive UI card with explicit **Confirm** or **Reject** buttons.
- **🚫 Context-Aware Guardrails**: Intelligent detection blocks accidental writes for negative statements (*"don't record 200 petrol"*, *"mat jodna"*) and hypothetical plans (*"might spend 500 tomorrow"*).
- **📊 Rich Generative UI Cards**: Interactive chat cards including:
  - **DashboardCard**: Income, spending limits, savings progress, and category breakdowns.
  - **ConfirmationCard**: Interactive approval for newly logged expenses, transfers, or edits.
  - **GoalCard**: Progress tracking toward specific savings targets.
  - **RewardCard**: Streaks and saver badges.
  - **QuickReplies**: One-tap contextual action buttons.
- **📅 Interactive Financial Calendar View**: Month-at-a-glance spending heat map with daily totals and single-click drill-downs into each day's transaction ledger.
- **🎯 Savings Goals & Milestones**: Set targets with optional target dates and weekly plans, backed by earmarked fund protections so you don't accidentally overspend reserved savings.
- **🔒 Enterprise-Grade Security & Isolation**:
  - PostgreSQL 17 **Row-Level Security (RLS)** strictly isolates user data at the database layer.
  - Complete `audit_log` tracking before/after snapshots for every mutation.
  - CSRF origin checks and rate limiting via SlowAPI.
- **🏠 Private & Local-First**: Designed to run seamlessly with local, self-hosted LLMs via **Ollama** (e.g. `qwen2.5:1.5b-instruct` or `qwen2.5:7b-instruct`) or any OpenAI-compatible endpoint.

---

## 🛠️ Architecture & Tech Stack

```mermaid
graph LR
    Client([User]) <--> Frontend[Frontend: React 18 + Vite + Tailwind]
    Frontend <-->|REST + SSE| Backend[Backend: FastAPI + psycopg3]
    Backend <-->|SQL with RLS| DB[(PostgreSQL 17)]
    Backend <-->|Chat & Intent Routing| LLM[LLM Engine: Ollama / Local Model]
```

- **Frontend**: React 18, Vite, Tailwind CSS, Lucide React icons.
- **Backend**: FastAPI, Python 3.11+, Pydantic v2, SlowAPI, psycopg 3.
- **Database**: PostgreSQL 17 with Row-Level Security (RLS).
- **Intelligence**: Intent Router with structured tool catalogs (`get_dashboard`, `list_transactions`, `propose_transaction`, etc.) and background model pre-warming.

---

## 📁 Project Structure

```
Munim AI/
├── backend/
│   ├── app/
│   │   ├── agent/          # LLM loop, prompts, parser, tools, context
│   │   ├── api/            # FastAPI endpoints (chat, accounts, insights, goals, etc.)
│   │   ├── domain/         # Core business logic (money, periods, insights, pending)
│   │   ├── intelligence/   # Local model wrapper and inference utilities
│   │   ├── orchestration/  # Intent router and agent workflows
│   │   ├── safety/         # Grounding, idempotency, and argument validation
│   │   ├── services/       # Transaction, budget, and savings services
│   │   ├── config.py       # Pydantic environment settings
│   │   ├── db.py           # Database connection pool and RLS context
│   │   └── main.py         # FastAPI application entrypoint
│   ├── migrations/         # PostgreSQL schema and RLS policies
│   ├── scripts/            # Database bootstrap and evaluation scripts
│   ├── tests/              # Pytest suite (RLS isolation, API, safety, tools)
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/     # Chat, CalendarView, Header, AuthModal
│   │   │   └── Cards/      # Generative UI cards (Dashboard, Goal, Confirmation, etc.)
│   │   ├── utils/          # Currency (INR) and date formatters
│   │   ├── App.jsx         # Root component with tab navigation
│   │   └── main.jsx
│   ├── public/             # PWA manifest, service worker, avatars
│   ├── package.json
│   ├── tailwind.config.js
│   └── vite.config.js
├── docker-compose.yml      # Orchestration for DB, Ollama, backend, and frontend
└── .env.example            # Sample configuration values
```

---

## 🚀 Quick Start

### Option A: Docker Compose (Recommended)

1. Clone or navigate to the project directory:
   ```bash
   cd "Munim AI"
   ```

2. Copy environment file:
   ```bash
   cp .env.example .env
   ```

3. Spin up all services:
   ```bash
   docker compose up -d
   ```

4. Pull the local model in Ollama:
   ```bash
   docker exec -it munim-ollama ollama pull qwen2.5:1.5b-instruct
   ```

5. Access the application:
   - **Frontend**: [http://localhost:3000](http://localhost:3000)
   - **Backend API & Swagger Docs**: [http://localhost:8000/docs](http://localhost:8000/docs)

---

### Option B: Local Development Setup

#### 1. Prerequisites
- **Python 3.11+**
- **Node.js 18+** & npm
- **PostgreSQL 17**
- **Ollama** (optional, or configure any OpenAI-compatible provider)

#### 2. Backend Setup
```bash
cd backend

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt -r requirements-dev.txt

# Configure .env (pointing to your local Postgres and LLM)
cp ../.env.example ../.env

# Bootstrap database and apply migrations
python scripts/bootstrap.py

# Start the API server
uvicorn app.main:app --reload --port 8000
```

#### 3. Frontend Setup
```bash
cd frontend

# Install packages
npm install

# Start Vite development server
npm run dev
```
Open [http://localhost:5173](http://localhost:5173) in your browser.

---

## 🧪 Running Tests

The test suite covers Row-Level Security isolation, conversational parser fidelity, grounding, and domain money services:

```bash
cd backend
pytest
```

---

## 🛡️ Safety & Financial Principles

1. **Integer Paise Everywhere**: Every financial balance, limit, and transaction is stored as an integer number of paise (`1 INR = 100 paise`). All monetary arithmetic avoids standard floating-point imprecision.
2. **Explicit User Approval**: The agent never deducts money or commits records autonomously without showing the user what was parsed.
3. **Auditability**: Every change creates a versioned audit trail in the `audit_log` table with `before` and `after` JSON state snapshots.
4. **Row-Level Security**: API queries execute under scoped database transactions where PostgreSQL RLS policies guarantee zero data leakage between different user accounts.

---

## 📄 License

This project is licensed under the [MIT License](LICENSE).
