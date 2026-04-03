import uuid
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class NodeType(str, Enum):
    trigger = "trigger"
    condition = "condition"
    llm_call = "llm_call"
    api_action = "api_action"
    human_step = "human_step"
    end = "end"


class WorkflowNode(BaseModel):
    node_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    type: NodeType
    label: str
    config: dict[str, Any] = Field(default_factory=dict)
    depends_on: list[str] = Field(default_factory=list)


class WorkflowDAG(BaseModel):
    nodes: list[WorkflowNode]
    edges: list[tuple[str, str]]
    metadata: dict[str, Any] = Field(default_factory=dict)
