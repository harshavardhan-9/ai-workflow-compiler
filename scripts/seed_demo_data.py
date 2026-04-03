"""Seed demo data into the workflow_compiler database.

Uses asyncpg directly (no SQLAlchemy ORM) for speed and simplicity.

Usage:
    DATABASE_URL=postgresql+asyncpg://... python scripts/seed_demo_data.py
"""

import asyncio
import json
import os
import uuid
from datetime import datetime, timedelta, timezone

import asyncpg

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _pg_url(url: str) -> str:
    """Strip SQLAlchemy driver prefix so asyncpg can use it directly."""
    return url.replace("postgresql+asyncpg://", "postgresql://")


def _now(offset_seconds: int = 0) -> datetime:
    return datetime.now(timezone.utc) + timedelta(seconds=offset_seconds)


def _step_results(statuses: dict[str, str]) -> str:
    """Build a JSON step_results_json blob for the given node_id → status map."""
    results = {}
    for node_id, status in statuses.items():
        results[node_id] = {
            "node_id": node_id,
            "status": status,
            "output": "Completed successfully." if status == "completed" else None,
            "error": "Step failed: upstream service timeout." if status == "failed" else None,
            "duration_ms": round(120 + hash(node_id) % 800, 2),
        }
    return json.dumps(results)


# ---------------------------------------------------------------------------
# Workflow definitions
# ---------------------------------------------------------------------------

WORKFLOWS = [
    {
        "name": "Invoice Chase & Escalation",
        "description": (
            "Chase overdue invoices, summarize replies, escalate after 3 days"
        ),
        "dag": {
            "nodes": [
                {"node_id": "inv-trigger", "type": "trigger", "label": "Invoice Overdue Detected", "config": {"event": "invoice.overdue"}, "depends_on": []},
                {"node_id": "inv-llm", "type": "llm_call", "label": "Summarize Payment History", "config": {"prompt": "Summarize payment history for invoice {{invoice_id}}"}, "depends_on": ["inv-trigger"]},
                {"node_id": "inv-cond", "type": "condition", "label": "3 Days Elapsed?", "config": {"expression": "days_overdue >= 3"}, "depends_on": ["inv-llm"]},
                {"node_id": "inv-api", "type": "api_action", "label": "Send Escalation Email", "config": {"url": "https://api.internal/notify", "method": "POST"}, "depends_on": ["inv-cond"]},
                {"node_id": "inv-end", "type": "end", "label": "Done", "config": {}, "depends_on": ["inv-api"]},
            ],
            "edges": [
                ["inv-trigger", "inv-llm"],
                ["inv-llm", "inv-cond"],
                ["inv-cond", "inv-api"],
                ["inv-api", "inv-end"],
            ],
            "metadata": {"version": "1.0", "description": "Invoice overdue escalation workflow"},
        },
        "runs": [
            {"status": "completed", "nodes": {"inv-trigger": "completed", "inv-llm": "completed", "inv-cond": "completed", "inv-api": "completed", "inv-end": "completed"}},
            {"status": "completed", "nodes": {"inv-trigger": "completed", "inv-llm": "completed", "inv-cond": "completed", "inv-api": "completed", "inv-end": "completed"}},
            {"status": "failed",    "nodes": {"inv-trigger": "completed", "inv-llm": "completed", "inv-cond": "completed", "inv-api": "failed"}},
            {"status": "completed", "nodes": {"inv-trigger": "completed", "inv-llm": "completed", "inv-cond": "completed", "inv-api": "completed", "inv-end": "completed"}},
            {"status": "waiting",   "nodes": {"inv-trigger": "completed", "inv-llm": "completed", "inv-cond": "waiting"}},
        ],
    },
    {
        "name": "New User Onboarding",
        "description": (
            "Onboard new user: send welcome email, create account, notify Slack"
        ),
        "dag": {
            "nodes": [
                {"node_id": "onb-trigger", "type": "trigger", "label": "User Signed Up", "config": {"event": "user.created"}, "depends_on": []},
                {"node_id": "onb-llm", "type": "llm_call", "label": "Generate Welcome Email", "config": {"prompt": "Write a welcome email for {{user_name}}"}, "depends_on": ["onb-trigger"]},
                {"node_id": "onb-api1", "type": "api_action", "label": "Send Welcome Email", "config": {"url": "https://api.sendgrid.com/v3/mail/send", "method": "POST"}, "depends_on": ["onb-llm"]},
                {"node_id": "onb-api2", "type": "api_action", "label": "Notify Slack", "config": {"url": "https://hooks.slack.com/services/XXX", "method": "POST"}, "depends_on": ["onb-api1"]},
                {"node_id": "onb-end", "type": "end", "label": "Onboarding Complete", "config": {}, "depends_on": ["onb-api2"]},
            ],
            "edges": [
                ["onb-trigger", "onb-llm"],
                ["onb-llm", "onb-api1"],
                ["onb-api1", "onb-api2"],
                ["onb-api2", "onb-end"],
            ],
            "metadata": {"version": "1.0", "description": "New user onboarding flow"},
        },
        "runs": [
            {"status": "completed", "nodes": {"onb-trigger": "completed", "onb-llm": "completed", "onb-api1": "completed", "onb-api2": "completed", "onb-end": "completed"}},
            {"status": "completed", "nodes": {"onb-trigger": "completed", "onb-llm": "completed", "onb-api1": "completed", "onb-api2": "completed", "onb-end": "completed"}},
            {"status": "completed", "nodes": {"onb-trigger": "completed", "onb-llm": "completed", "onb-api1": "completed", "onb-api2": "completed", "onb-end": "completed"}},
            {"status": "completed", "nodes": {"onb-trigger": "completed", "onb-llm": "completed", "onb-api1": "completed", "onb-api2": "completed", "onb-end": "completed"}},
            {"status": "failed",    "nodes": {"onb-trigger": "completed", "onb-llm": "completed", "onb-api1": "failed"}},
        ],
    },
    {
        "name": "API Health Monitor & Auto-Restart",
        "description": (
            "Monitor API health, alert on failure, auto-restart service"
        ),
        "dag": {
            "nodes": [
                {"node_id": "mon-trigger", "type": "trigger", "label": "Health Check Scheduled", "config": {"cron": "*/5 * * * *"}, "depends_on": []},
                {"node_id": "mon-api", "type": "api_action", "label": "Ping Health Endpoint", "config": {"url": "https://api.myapp.com/health", "method": "GET"}, "depends_on": ["mon-trigger"]},
                {"node_id": "mon-cond", "type": "condition", "label": "Is Service Down?", "config": {"expression": "status_code != 200"}, "depends_on": ["mon-api"]},
                {"node_id": "mon-human", "type": "human_step", "label": "Alert On-Call Engineer", "config": {"channel": "pagerduty"}, "depends_on": ["mon-cond"]},
                {"node_id": "mon-end", "type": "end", "label": "Resolved", "config": {}, "depends_on": ["mon-human"]},
            ],
            "edges": [
                ["mon-trigger", "mon-api"],
                ["mon-api", "mon-cond"],
                ["mon-cond", "mon-human"],
                ["mon-human", "mon-end"],
            ],
            "metadata": {"version": "1.0", "description": "API health monitor with alert and auto-restart"},
        },
        "runs": [
            {"status": "completed", "nodes": {"mon-trigger": "completed", "mon-api": "completed", "mon-cond": "completed", "mon-human": "completed", "mon-end": "completed"}},
            {"status": "failed",    "nodes": {"mon-trigger": "completed", "mon-api": "failed"}},
            {"status": "completed", "nodes": {"mon-trigger": "completed", "mon-api": "completed", "mon-cond": "completed", "mon-human": "completed", "mon-end": "completed"}},
            {"status": "failed",    "nodes": {"mon-trigger": "completed", "mon-api": "completed", "mon-cond": "failed"}},
            {"status": "completed", "nodes": {"mon-trigger": "completed", "mon-api": "completed", "mon-cond": "completed", "mon-human": "completed", "mon-end": "completed"}},
        ],
    },
]


# ---------------------------------------------------------------------------
# Seeding
# ---------------------------------------------------------------------------

async def seed(database_url: str) -> None:
    conn = await asyncpg.connect(_pg_url(database_url))
    try:
        for wf in WORKFLOWS:
            wf_id = str(uuid.uuid4())
            now = _now()

            await conn.execute(
                """
                INSERT INTO workflow_definitions (id, name, description, dag_json, created_at, status)
                VALUES ($1, $2, $3, $4, $5, $6)
                """,
                wf_id,
                wf["name"],
                wf["description"],
                json.dumps(wf["dag"]),
                now,
                "active",
            )

            for i, run in enumerate(wf["runs"]):
                run_id = str(uuid.uuid4())
                created_at = _now(-(len(wf["runs"]) - i) * 3600)  # spread over hours
                is_terminal = run["status"] in ("completed", "failed")
                completed_at = _now(-(len(wf["runs"]) - i) * 3600 + 45) if is_terminal else None

                await conn.execute(
                    """
                    INSERT INTO workflow_runs (id, workflow_id, status, step_results_json, created_at, completed_at)
                    VALUES ($1, $2, $3, $4, $5, $6)
                    """,
                    run_id,
                    wf_id,
                    run["status"],
                    _step_results(run["nodes"]),
                    created_at,
                    completed_at,
                )

            print(f"Seeded workflow: {wf['name']} with 5 runs")

    finally:
        await conn.close()


async def main() -> None:
    database_url = os.environ.get(
        "DATABASE_URL",
        "postgresql+asyncpg://postgres:postgres@localhost:5432/workflow_compiler",
    )
    await seed(database_url)


if __name__ == "__main__":
    asyncio.run(main())
