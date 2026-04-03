import uuid
from typing import Dict, Optional
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from src.database import get_session, WorkflowRun

router = APIRouter(prefix="/api/workflows", tags=["kpis"])

class WorkflowKPIs(BaseModel):
    total_runs: int
    success_rate_pct: float
    avg_duration_ms: float
    failure_breakdown: Dict[str, int]
    cost_usd_total: float
    most_common_failure_step: Optional[str]

@router.get("/{id}/kpis", response_model=WorkflowKPIs)
async def get_workflow_kpis(id: uuid.UUID, session: AsyncSession = Depends(get_session)):
    stmt = select(WorkflowRun).where(WorkflowRun.workflow_id == id)
    result = await session.execute(stmt)
    runs = result.scalars().all()
    
    total_runs = len(runs)
    if total_runs == 0:
        return WorkflowKPIs(
            total_runs=0,
            success_rate_pct=0.0,
            avg_duration_ms=0.0,
            failure_breakdown={},
            cost_usd_total=0.0,
            most_common_failure_step=None
        )

    completed_runs = 0
    total_duration = 0.0
    runs_with_duration = 0
    failure_breakdown: Dict[str, int] = {}

    for run in runs:
        if run.status == "completed":
            completed_runs += 1
            
        if run.completed_at and run.created_at:
            duration = (run.completed_at - run.created_at).total_seconds() * 1000.0
            total_duration += duration
            runs_with_duration += 1
            
        # Parse step_results_json to count failures
        for node_id, data in run.step_results_json.items():
            if data.get("status") == "failed":
                failure_breakdown[node_id] = failure_breakdown.get(node_id, 0) + 1

    success_rate_pct = (completed_runs / total_runs) * 100
    avg_duration_ms = total_duration / runs_with_duration if runs_with_duration > 0 else 0.0
    
    most_common_failure_step = None
    if failure_breakdown:
        most_common_failure_step = max(failure_breakdown.items(), key=lambda x: x[1])[0]

    # Handle missing table gracefully for total cost 
    cost_usd_total = 0.0
    try:
        cost_stmt = text("SELECT sum(cost_usd) FROM llm_audit_log WHERE workflow_id = :wf_id")
        cost_result = await session.execute(cost_stmt, {"wf_id": id})
        sum_val = cost_result.scalar()
        if sum_val:
            cost_usd_total = float(sum_val)
    except Exception:
        # Table might not exist, that's fine
        pass
        
    return WorkflowKPIs(
        total_runs=total_runs,
        success_rate_pct=success_rate_pct,
        avg_duration_ms=avg_duration_ms,
        failure_breakdown=failure_breakdown,
        cost_usd_total=cost_usd_total,
        most_common_failure_step=most_common_failure_step
    )
