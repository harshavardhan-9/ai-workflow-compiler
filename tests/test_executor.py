import pytest
import uuid
from unittest.mock import AsyncMock, MagicMock, patch
from typing import Any, Dict

from src.parser.models import WorkflowDAG, WorkflowNode, NodeType
from src.executor.executor import WorkflowExecutor
from src.executor.models import ExecutionStatus, StepResult

@pytest.fixture
def mock_db_session():
    with patch("src.executor.executor.AsyncSessionLocal") as mock:
        # yield a mock session that can be used in async with
        mock_instance = AsyncMock()
        mock.return_value.__aenter__.return_value = mock_instance
        yield mock_instance

@pytest.fixture
def run_context():
    return {"user_query": "Hello world"}


@pytest.mark.asyncio
async def test_workflow_executor_happy_path(mock_db_session, run_context):
    dag = WorkflowDAG(
        nodes=[
            WorkflowNode(node_id="trigger1", type=NodeType.trigger, label="Start"),
            WorkflowNode(
                node_id="llm1", 
                type=NodeType.llm_call, 
                label="Process", 
                config={"prompt": "Task: $user_query"},
                depends_on=["trigger1"]
            ),
            WorkflowNode(
                node_id="end1", 
                type=NodeType.end, 
                label="End", 
                depends_on=["llm1"]
            ),
        ],
        edges=[("trigger1", "llm1"), ("llm1", "end1")]
    )

    executor = WorkflowExecutor()
    wf_id = uuid.uuid4()

    mock_create = AsyncMock()
    mock_create.return_value.choices = [
        type("Choice", (), {"message": type("Message", (), {"content": "LLM response"})})()
    ]
    mock_client = MagicMock()
    mock_client.chat.completions.create = mock_create

    with patch("src.executor.handlers._get_openai_client", return_value=mock_client):
        result = await executor.execute(wf_id, dag, run_context)

        assert result.status == ExecutionStatus.completed
        assert "trigger1" in result.step_results
        assert "llm1" in result.step_results
        assert "end1" in result.step_results
        assert result.step_results["llm1"].output == "LLM response"


@pytest.mark.asyncio
async def test_workflow_executor_condition_branching(mock_db_session, run_context):
    dag = WorkflowDAG(
        nodes=[
            WorkflowNode(node_id="trigger1", type=NodeType.trigger, label="Start"),
            WorkflowNode(
                node_id="cond1", 
                type=NodeType.condition, 
                label="Condition", 
                config={"expression": "user_query == 'wrong'"}, # Evaluates to false with 'Hello world'
                depends_on=["trigger1"]
            ),
            WorkflowNode(
                node_id="action1", 
                type=NodeType.llm_call, 
                label="Action", 
                depends_on=["cond1"]
            ),
        ],
        edges=[("trigger1", "cond1"), ("cond1", "action1")]
    )

    executor = WorkflowExecutor()
    wf_id = uuid.uuid4()
    
    result = await executor.execute(wf_id, dag, run_context)

    # Condition returns false, so 'action1' is skipped
    assert result.status == ExecutionStatus.completed
    assert "trigger1" in result.step_results
    assert "cond1" in result.step_results
    assert result.step_results["cond1"].output is False
    assert "action1" not in result.step_results


@pytest.mark.asyncio
async def test_workflow_executor_failed_node(mock_db_session, run_context):
    dag = WorkflowDAG(
        nodes=[
            WorkflowNode(node_id="trigger1", type=NodeType.trigger, label="Start"),
            WorkflowNode(
                node_id="fail1", 
                type=NodeType.api_action, 
                label="Action", 
                config={"url": "http://invalid-url-that-fails.com"},
                depends_on=["trigger1"]
            ),
            WorkflowNode(
                node_id="after_fail", 
                type=NodeType.end, 
                label="End", 
                depends_on=["fail1"]
            ),
        ],
        edges=[("trigger1", "fail1"), ("fail1", "after_fail")]
    )

    executor = WorkflowExecutor()
    wf_id = uuid.uuid4()
    
    with patch("src.executor.handlers.httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.side_effect = Exception("Connection error")
        result = await executor.execute(wf_id, dag, run_context)

        assert result.status == ExecutionStatus.failed
        assert "trigger1" in result.step_results
        assert "fail1" in result.step_results
        assert result.step_results["fail1"].status == ExecutionStatus.failed
        assert "Connection error" in result.step_results["fail1"].error
        assert "after_fail" not in result.step_results
