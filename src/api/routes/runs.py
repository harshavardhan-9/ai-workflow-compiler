import uuid
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.database import WorkflowDefinition, WorkflowRun, get_session
from src.parser.models import WorkflowDAG
from src.executor.executor import WorkflowExecutor
from src.executor.models import ExecutionResult, ExecutionStatus, StepResult

router = APIRouter(prefix="/api/workflows", tags=["runs"])

class RunRequest(BaseModel):
    run_context: Dict[str, Any] = {}

class RunResponse(BaseModel):
    run_id: uuid.UUID
    workflow_id: uuid.UUID
    status: ExecutionStatus
    step_results: Dict[str, StepResult]
    total_duration_ms: float

@router.post("/{workflow_id}/run", response_model=ExecutionResult)
async def run_workflow(
    workflow_id: uuid.UUID,
    body: RunRequest,
    session: AsyncSession = Depends(get_session)
) -> ExecutionResult:
    # 1. Fetch the workflow definition
    stmt = select(WorkflowDefinition).where(WorkflowDefinition.id == workflow_id)
    result = await session.execute(stmt)
    workflow_def = result.scalar_one_or_none()

    if not workflow_def:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Workflow definition {workflow_id} not found"
        )

    # 2. Parse DAG
    dag = WorkflowDAG.model_validate(workflow_def.dag_json)

    # 3. Execute
    executor = WorkflowExecutor()
    execution_result = await executor.execute(workflow_id, dag, body.run_context)

    return execution_result

@router.get("/{workflow_id}/runs", response_model=List[ExecutionResult])
async def list_runs(
    workflow_id: uuid.UUID,
    session: AsyncSession = Depends(get_session)
) -> List[ExecutionResult]:
    stmt = select(WorkflowRun).where(WorkflowRun.workflow_id == workflow_id).order_by(WorkflowRun.created_at.desc())
    result = await session.execute(stmt)
    runs = result.scalars().all()

    response_runs = []
    for run in runs:
        # Convert step_results_json back into Dict[str, StepResult]
        # In Python, we have to parse dict into models if we return ExecutionResult models directly
        step_results = {}
        for k, v in run.step_results_json.items():
            step_results[k] = StepResult.model_validate(v)
            
        # compute duration from created_at and completed_at if completed_at exists
        duration_ms = 0.0
        if run.completed_at and run.created_at:
            duration_ms = (run.completed_at - run.created_at).total_seconds() * 1000.0

        response_runs.append(
            ExecutionResult(
                run_id=run.id,
                workflow_id=run.workflow_id,
                status=ExecutionStatus(run.status),
                step_results=step_results,
                total_duration_ms=duration_ms
            )
        )

    return response_runs
