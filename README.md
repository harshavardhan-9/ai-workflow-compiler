# AI Workflow Compiler

A production-grade engine that converts plain-English business process descriptions into executable workflow DAGs using GPT-4o. It persists every workflow and run to PostgreSQL and exposes a React dashboard for real-time inspection and KPI tracking.

## Architecture

```
description
    │
    ▼
WorkflowEngine
    │
    ├─── WorkflowParser ──► OpenAI (gpt-4o) ──► WorkflowDAG (Pydantic)
    │                                                    │
    │                                                    ▼
    │                                          WorkflowDefinition
    │                                          (PostgreSQL persist)
    │
    └─── WorkflowExecutor ──► step-by-step execution
              │                (trigger / condition / llm_call /
              │                 api_action / human_step / end)
              ▼
        WorkflowRun + step_results_json
        (PostgreSQL persist)
              │
              ▼
        React Dashboard (/api/workflows, /api/workflows/{id}/kpis)
```

## Setup

```bash
# 1. Copy environment variables
cp .env.example .env
# Edit .env and set OPENAI_API_KEY

# 2. Start all services (PostgreSQL + API + Frontend)
docker-compose up --build

# 3. Seed demo data (optional — requires a running DB)
python scripts/seed_demo_data.py
```

The frontend is available at **http://localhost:3000** and the API at **http://localhost:8000/docs**.

## Environment Variables

| Variable | Description | Example |
|---|---|---|
| `DATABASE_URL` | Async PostgreSQL DSN (asyncpg driver) | `postgresql+asyncpg://workflow:workflow@db:5432/workflow_db` |
| `OPENAI_API_KEY` | OpenAI secret key for GPT-4o calls | `sk-...` |
| `VITE_API_URL` | Base URL the frontend uses for API calls | `http://localhost:8000` |

## Demo Mode
Set `OPENAI_API_KEY=mock` in `.env` to run without OpenAI credits.
The parser returns a representative 5-node DAG and the executor
returns mock responses — all DB persistence, KPI tracking, and
dashboard features work identically to production mode.
## Example Usage

```python
import asyncio
from src.config import settings
from src.database import AsyncSessionLocal
from src.workflow_engine import WorkflowEngine

engine = WorkflowEngine(settings=settings, session_factory=AsyncSessionLocal)
result = asyncio.run(
    engine.run_from_description(
        description="Chase overdue invoices, summarize replies, escalate after 3 days",
        name="Invoice Chase Flow",
    )
)
print(result.status, result.total_duration_ms)
```

## API Reference

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/workflows/parse` | Parse a description and persist the DAG |
| `POST` | `/api/workflows/{id}/run` | Execute a saved workflow |
| `GET` | `/api/workflows/{id}/runs` | List all runs for a workflow |
| `GET` | `/api/workflows` | List all workflows |
| `GET` | `/api/workflows/{id}` | Get workflow detail + run history |
| `GET` | `/api/workflows/{id}/kpis` | Success rate, avg duration, failure breakdown |
| `GET` | `/api/runs/{run_id}` | Full step-by-step execution trace |
| `GET` | `/api/health` | Health check |

## Running Tests

```bash
pytest tests/ -v
```

All 13 tests run with mocked OpenAI and mocked database sessions — no live services required.

## Project Structure

```
ai-workflow-compiler/
├── src/
│   ├── workflow_engine.py      # Top-level orchestrator
│   ├── config.py               # Settings (pydantic-settings)
│   ├── database.py             # SQLAlchemy models + session
│   ├── parser/
│   │   ├── models.py           # WorkflowDAG, WorkflowNode, NodeType
│   │   └── parser.py           # WorkflowParser (GPT-4o + retry)
│   ├── executor/
│   │   ├── executor.py         # WorkflowExecutor (topological sort)
│   │   ├── handlers.py         # Per-node-type execution logic
│   │   └── models.py           # ExecutionResult, StepResult
│   └── api/
│       ├── main.py             # FastAPI app
│       └── routes/
│           ├── workflows.py    # POST /api/workflows/parse
│           ├── runs.py         # Run + list runs
│           ├── inspect.py      # List, detail, delete, trace
│           └── kpis.py         # KPI aggregation
├── migrations/
│   └── versions/
│       ├── 003_workflow_definitions.py
│       ├── 004_workflow_runs.py
│       └── 005_workflow_kpi_indexes.py
├── tests/
│   ├── conftest.py
│   ├── test_parser.py
│   ├── test_executor.py
│   ├── test_inspect.py
│   └── test_workflow_engine.py
├── scripts/
│   └── seed_demo_data.py
├── frontend/                   # React + Vite dashboard
├── Dockerfile.api
├── frontend/Dockerfile.frontend
└── docker-compose.yml
```
