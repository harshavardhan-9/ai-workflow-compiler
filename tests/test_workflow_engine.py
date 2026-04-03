"""Tests for WorkflowEngine — parser and executor are fully mocked."""

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.config import settings
from src.executor.models import ExecutionResult, ExecutionStatus, StepResult
from src.parser.models import NodeType, WorkflowDAG, WorkflowNode
from src.workflow_engine import WorkflowEngine

# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------

TRIGGER_ID = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
END_ID = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"

SAMPLE_DAG = WorkflowDAG(
    nodes=[
        WorkflowNode(node_id=TRIGGER_ID, type=NodeType.trigger, label="Start"),
        WorkflowNode(node_id=END_ID, type=NodeType.end, label="End", depends_on=[TRIGGER_ID]),
    ],
    edges=[(TRIGGER_ID, END_ID)],
    metadata={"version": "1.0", "description": "test"},
)


def _make_execution_result(workflow_id: uuid.UUID) -> ExecutionResult:
    return ExecutionResult(
        run_id=uuid.uuid4(),
        workflow_id=workflow_id,
        status=ExecutionStatus.completed,
        step_results={
            TRIGGER_ID: StepResult(node_id=TRIGGER_ID, status=ExecutionStatus.completed),
            END_ID: StepResult(node_id=END_ID, status=ExecutionStatus.completed),
        },
        total_duration_ms=42.0,
    )


def _make_session_factory() -> MagicMock:
    """Return a mock async_sessionmaker whose context manager commits cleanly."""
    mock_session = AsyncMock()
    mock_session.add = MagicMock()
    mock_session.commit = AsyncMock()

    mock_factory = MagicMock()
    mock_factory.return_value.__aenter__ = AsyncMock(return_value=mock_session)
    mock_factory.return_value.__aexit__ = AsyncMock(return_value=False)
    return mock_factory


# ---------------------------------------------------------------------------
# Test 1: happy path — parser + executor mocked, ExecutionResult returned
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_run_from_description_happy_path() -> None:
    """WorkflowEngine.run_from_description returns the executor's ExecutionResult."""
    mock_factory = _make_session_factory()
    engine = WorkflowEngine(settings=settings, session_factory=mock_factory)

    fixed_workflow_id: list[uuid.UUID] = []

    with (
        patch(
            "src.workflow_engine.WorkflowParser.parse",
            new_callable=AsyncMock,
            return_value=SAMPLE_DAG,
        ) as mock_parse,
        patch(
            "src.workflow_engine.WorkflowExecutor.execute",
            new_callable=AsyncMock,
        ) as mock_execute,
    ):
        # Side-effect captures the workflow_id and returns a matching result
        async def _side_effect(workflow_id: uuid.UUID, dag: WorkflowDAG, run_context: dict):
            fixed_workflow_id.append(workflow_id)
            return _make_execution_result(workflow_id)

        mock_execute.side_effect = _side_effect

        result = await engine.run_from_description(
            description="Send a welcome email after signup.",
            name="Welcome Email Flow",
            run_context={"user": "alice"},
        )

    assert isinstance(result, ExecutionResult)
    assert result.status == ExecutionStatus.completed
    assert len(fixed_workflow_id) == 1
    assert result.workflow_id == fixed_workflow_id[0]
    mock_parse.assert_awaited_once()
    mock_execute.assert_awaited_once()

    # Confirm the session was used to persist a WorkflowDefinition
    mock_session = mock_factory.return_value.__aenter__.return_value
    mock_session.add.assert_called_once()
    mock_session.commit.assert_called_once()


# ---------------------------------------------------------------------------
# Test 2: parse failure propagates as ValueError
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_run_from_description_parse_failure() -> None:
    """WorkflowEngine propagates ValueError from the parser without touching the DB."""
    mock_factory = _make_session_factory()
    engine = WorkflowEngine(settings=settings, session_factory=mock_factory)

    with patch(
        "src.workflow_engine.WorkflowParser.parse",
        new_callable=AsyncMock,
        side_effect=ValueError("Failed to parse workflow after 3 attempts."),
    ):
        with pytest.raises(ValueError, match="Failed to parse workflow"):
            await engine.run_from_description(
                description="This will fail.",
                name="Bad Workflow",
            )

    # DB must NOT have been touched when parsing fails
    mock_session = mock_factory.return_value.__aenter__.return_value
    mock_session.add.assert_not_called()
    mock_session.commit.assert_not_called()
