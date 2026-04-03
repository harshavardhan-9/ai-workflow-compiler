import uuid
from typing import List, Optional, Dict
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession
from src.database import get_session, WorkflowDefinition, WorkflowRun

router = APIRouter(prefix="/api/workflows", tags=["inspect"])

class WorkflowListItem(BaseModel):
    id: uuid.UUID
    name: str
    description: str
    created_at: datetime
    status: str
    run_count: int
    last_run_status: Optional[str]

class RunSummary(BaseModel):
    run_id: uuid.UUID
    status: str
    total_duration_ms: float
    created_at: datetime

class WorkflowDetail(BaseModel):
    id: uuid.UUID
    name: str
    description: str
    created_at: datetime
    status: str
    dag_json: dict
    run_history_summary: List[RunSummary]

class StepResultTrace(BaseModel):
    node_id: str
    status: str
    output: Optional[str | dict | list | bool | int | float] = None
    error: Optional[str] = None
    duration_ms: float

class RunExecutionTrace(BaseModel):
    id: uuid.UUID
    workflow_id: uuid.UUID
    status: str
    created_at: datetime
    completed_at: Optional[datetime]
    step_results: List[StepResultTrace]

@router.get("", response_model=List[WorkflowListItem])
async def list_workflows(session: AsyncSession = Depends(get_session)):
    stmt = (
        select(WorkflowDefinition)
        .where(WorkflowDefinition.status != "archived")
        .order_by(WorkflowDefinition.created_at.desc())
    )
    result = await session.execute(stmt)
    workflows = result.scalars().all()

    response_items = []
    for wf in workflows:
        # Get run count
        count_stmt = select(func.count(WorkflowRun.id)).where(WorkflowRun.workflow_id == wf.id)
        count_result = await session.execute(count_stmt)
        run_count = count_result.scalar_one()

        # Get last run status
        last_run_stmt = (
            select(WorkflowRun.status)
            .where(WorkflowRun.workflow_id == wf.id)
            .order_by(WorkflowRun.created_at.desc())
            .limit(1)
        )
        last_run_result = await session.execute(last_run_stmt)
        last_run_status = last_run_result.scalar_one_or_none()

        response_items.append(
            WorkflowListItem(
                id=wf.id,
                name=wf.name,
                description=wf.description,
                created_at=wf.created_at,
                status=wf.status,
                run_count=run_count,
                last_run_status=last_run_status
            )
        )
    return response_items

@router.get("/{id}", response_model=WorkflowDetail)
async def get_workflow(id: uuid.UUID, session: AsyncSession = Depends(get_session)):
    stmt = select(WorkflowDefinition).where(WorkflowDefinition.id == id)
    result = await session.execute(stmt)
    wf = result.scalar_one_or_none()
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
        
    runs_stmt = (
        select(WorkflowRun)
        .where(WorkflowRun.workflow_id == id)
        .order_by(desc(WorkflowRun.created_at))
        .limit(10)
    )
    runs_result = await session.execute(runs_stmt)
    recent_runs = runs_result.scalars().all()
    
    run_history_summary = []
    for run in recent_runs:
        duration_ms = 0.0
        if run.completed_at and run.created_at:
            duration_ms = (run.completed_at - run.created_at).total_seconds() * 1000.0
        run_history_summary.append(
            RunSummary(
                run_id=run.id,
                status=run.status,
                total_duration_ms=duration_ms,
                created_at=run.created_at
            )
        )

    return WorkflowDetail(
        id=wf.id,
        name=wf.name,
        description=wf.description,
        created_at=wf.created_at,
        status=wf.status,
        dag_json=wf.dag_json,
        run_history_summary=run_history_summary
    )

@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_workflow(id: uuid.UUID, session: AsyncSession = Depends(get_session)):
    stmt = select(WorkflowDefinition).where(WorkflowDefinition.id == id)
    result = await session.execute(stmt)
    wf = result.scalar_one_or_none()
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    
    wf.status = "archived"
    await session.commit()
    return None

runs_inspect_router = APIRouter(prefix="/api/runs", tags=["inspect-runs"])

@runs_inspect_router.get("/{run_id}", response_model=RunExecutionTrace)
async def get_run_trace(run_id: uuid.UUID, session: AsyncSession = Depends(get_session)):
    stmt = select(WorkflowRun).where(WorkflowRun.id == run_id)
    result = await session.execute(stmt)
    run = result.scalar_one_or_none()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
        
    step_results = []
    for node_id, data in run.step_results_json.items():
        step_results.append(
            StepResultTrace(
                node_id=node_id,
                status=data.get("status", ""),
                output=data.get("output"),
                error=data.get("error"),
                duration_ms=data.get("duration_ms", 0.0)
            )
        )
    
    # Sort by duration_ms descending
    step_results.sort(key=lambda s: s.duration_ms, reverse=True)
    
    return RunExecutionTrace(
        id=run.id,
        workflow_id=run.workflow_id,
        status=run.status,
        created_at=run.created_at,
        completed_at=run.completed_at,
        step_results=step_results
    )
