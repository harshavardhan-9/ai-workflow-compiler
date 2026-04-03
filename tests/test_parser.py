"""pytest tests for WorkflowParser — all OpenAI calls are mocked."""

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from src.parser.models import NodeType, WorkflowDAG
from src.parser.parser import WorkflowParser

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_dag_json(nodes: list[dict], edges: list[list[str]] | None = None) -> str:
    return json.dumps(
        {
            "nodes": nodes,
            "edges": edges or [],
            "metadata": {"version": "1.0", "description": "test workflow"},
        }
    )


def _mock_choice(content: str) -> SimpleNamespace:
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))]
    )


VALID_DAG_JSON = _make_dag_json(
    nodes=[
        {
            "node_id": "11111111-1111-1111-1111-111111111111",
            "type": "trigger",
            "label": "New customer signup",
            "config": {"event": "user.created"},
            "depends_on": [],
        },
        {
            "node_id": "22222222-2222-2222-2222-222222222222",
            "type": "llm_call",
            "label": "Generate welcome email",
            "config": {"prompt": "Write a welcome email for {{user.name}}"},
            "depends_on": ["11111111-1111-1111-1111-111111111111"],
        },
        {
            "node_id": "33333333-3333-3333-3333-333333333333",
            "type": "api_action",
            "label": "Send email via SendGrid",
            "config": {"endpoint": "https://api.sendgrid.com/v3/mail/send"},
            "depends_on": ["22222222-2222-2222-2222-222222222222"],
        },
        {
            "node_id": "44444444-4444-4444-4444-444444444444",
            "type": "end",
            "label": "Done",
            "config": {},
            "depends_on": ["33333333-3333-3333-3333-333333333333"],
        },
    ],
    edges=[
        ["11111111-1111-1111-1111-111111111111", "22222222-2222-2222-2222-222222222222"],
        ["22222222-2222-2222-2222-222222222222", "33333333-3333-3333-3333-333333333333"],
        ["33333333-3333-3333-3333-333333333333", "44444444-4444-4444-4444-444444444444"],
    ],
)


# ---------------------------------------------------------------------------
# Test 1: Valid response on first attempt
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_parse_valid_response_first_attempt() -> None:
    """Parser returns a correct WorkflowDAG when the model responds with valid JSON."""
    mock_create = AsyncMock(return_value=_mock_choice(VALID_DAG_JSON))

    with patch(
        "src.parser.parser.AsyncOpenAI",
        return_value=SimpleNamespace(
            chat=SimpleNamespace(completions=SimpleNamespace(create=mock_create))
        ),
    ):
        parser = WorkflowParser(api_key="test-key")
        dag = await parser.parse("When a new customer signs up, generate a welcome email and send it.")

    assert isinstance(dag, WorkflowDAG)
    assert len(dag.nodes) == 4

    node_types = {n.type for n in dag.nodes}
    assert NodeType.trigger in node_types
    assert NodeType.llm_call in node_types
    assert NodeType.api_action in node_types
    assert NodeType.end in node_types

    assert len(dag.edges) == 3
    assert mock_create.call_count == 1


# ---------------------------------------------------------------------------
# Test 2: Invalid JSON on first attempt → retries → succeeds on second call
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_parse_retries_on_invalid_json_then_succeeds() -> None:
    """Parser retries when the model first returns invalid JSON, succeeds on 2nd call."""
    invalid_response = "Sorry, I cannot parse that."  # Not JSON

    mock_create = AsyncMock(
        side_effect=[
            _mock_choice(invalid_response),
            _mock_choice(VALID_DAG_JSON),
        ]
    )

    with patch(
        "src.parser.parser.AsyncOpenAI",
        return_value=SimpleNamespace(
            chat=SimpleNamespace(completions=SimpleNamespace(create=mock_create))
        ),
    ):
        parser = WorkflowParser(api_key="test-key")
        dag = await parser.parse("Send a welcome email after signup.")

    assert isinstance(dag, WorkflowDAG)
    assert len(dag.nodes) == 4
    # First attempt failed; second succeeded — two total calls
    assert mock_create.call_count == 2


# ---------------------------------------------------------------------------
# Test 3: All retries exhausted → raises ValueError
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_parse_raises_after_all_retries_exhausted() -> None:
    """Parser raises ValueError when all 3 attempts (1 + 2 retries) return bad JSON."""
    bad_response = "This is definitely not JSON at all."

    # MAX_RETRIES = 2 means 3 total attempts
    mock_create = AsyncMock(
        side_effect=[
            _mock_choice(bad_response),
            _mock_choice(bad_response),
            _mock_choice(bad_response),
        ]
    )

    with patch(
        "src.parser.parser.AsyncOpenAI",
        return_value=SimpleNamespace(
            chat=SimpleNamespace(completions=SimpleNamespace(create=mock_create))
        ),
    ):
        parser = WorkflowParser(api_key="test-key")

        with pytest.raises(ValueError, match="Failed to parse workflow"):
            await parser.parse("Describe an impossible workflow.")

    assert mock_create.call_count == 3
