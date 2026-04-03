from typing import Any, Dict, Optional
import uuid
from pydantic import BaseModel, ConfigDict
from enum import Enum

class ExecutionStatus(str, Enum):
    completed = "completed"
    failed = "failed"
    waiting = "waiting"

class StepResult(BaseModel):
    node_id: str
    status: ExecutionStatus
    output: Optional[Any] = None
    error: Optional[str] = None
    duration_ms: float = 0.0

class ExecutionResult(BaseModel):
    run_id: uuid.UUID
    workflow_id: uuid.UUID
    status: ExecutionStatus
    step_results: Dict[str, StepResult]
    total_duration_ms: float = 0.0

    model_config = ConfigDict(from_attributes=True)
