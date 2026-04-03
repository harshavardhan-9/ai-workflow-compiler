import pytest
import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

from src.database import WorkflowDefinition, WorkflowRun, get_session
from src.api.main import app
from fastapi.testclient import TestClient

# Mock session fixture
@pytest.fixture
def mock_session():
    mock_sess = AsyncMock()
    app.dependency_overrides[get_session] = lambda: mock_sess
    yield mock_sess
    app.dependency_overrides.clear()

@pytest.fixture
def test_client():
    return TestClient(app)
    
class MockResult:
    def __init__(self, items, is_scalar=True):
        self.items = items
        self.is_scalar = is_scalar
        
    def scalars(self):
        return self
        
    def all(self):
        return self.items
        
    def scalar_one(self):
        return self.items[0] if self.items else 0
        
    def scalar_one_or_none(self):
        return self.items[0] if self.items else None
        
    def scalar(self):
        return self.items[0] if self.items else None

@pytest.mark.asyncio
async def test_list_workflows_returns_correct_shape(test_client, mock_session):
    wf_id = uuid.uuid4()
    wf_mock = WorkflowDefinition(
        id=wf_id,
        name="Test Workflow",
        description="A test",
        created_at=datetime.now(timezone.utc),
        status="active"
    )
    
    # We call DB 3 times for one workflow
    def mock_execute_side_effect(stmt, *args, **kwargs):
        stmt_str = str(stmt).lower()
        if "count" in stmt_str:
            return MockResult([5])
        elif "limit" in stmt_str:
            return MockResult(["completed"])
        else:
            return MockResult([wf_mock])
            
    mock_session.execute.side_effect = AsyncMock(side_effect=mock_execute_side_effect)

    # Note: TestClient is sync, but the underlying routes are async, FastAPI handles it.
    response = test_client.get("/api/workflows")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["id"] == str(wf_id)
    assert data[0]["run_count"] == 5
    assert data[0]["last_run_status"] == "completed"


@pytest.mark.asyncio
async def test_get_workflow_by_id_includes_run_history(test_client, mock_session):
    wf_id = uuid.uuid4()
    run_id = uuid.uuid4()
    base_time = datetime.now(timezone.utc)
    
    wf_mock = WorkflowDefinition(
        id=wf_id, name="W1", description="D1", created_at=base_time, status="active",
        dag_json={"nodes": []}
    )
    
    run_mock = WorkflowRun(
        id=run_id, workflow_id=wf_id, status="completed", 
        created_at=base_time, completed_at=base_time
    )
    
    def mock_execute(stmt, *args, **kwargs):
        stmt_str = str(stmt).lower()
        if "workflow_runs" in stmt_str:
            return MockResult([run_mock])
        else:
            return MockResult([wf_mock])
            
    mock_session.execute.side_effect = AsyncMock(side_effect=mock_execute)

    response = test_client.get(f"/api/workflows/{wf_id}")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(wf_id)
    assert data["dag_json"] == {"nodes": []}
    assert len(data["run_history_summary"]) == 1
    assert data["run_history_summary"][0]["run_id"] == str(run_id)


@pytest.mark.asyncio
async def test_kpis_failure_breakdown_parsed_correctly(test_client, mock_session):
    wf_id = uuid.uuid4()
    base_time = datetime.now(timezone.utc)
    
    # 2 runs: 1 success, 1 failed. The failed one has "node_a" failing.
    r1 = WorkflowRun(id=uuid.uuid4(), workflow_id=wf_id, status="completed", created_at=base_time, completed_at=base_time, step_results_json={"node_a": {"status": "completed", "duration_ms": 100}})
    r2 = WorkflowRun(id=uuid.uuid4(), workflow_id=wf_id, status="failed", created_at=base_time, completed_at=base_time, step_results_json={"node_a": {"status": "failed", "duration_ms": 100}, "node_b": {"status": "waiting"}})
    
    def mock_execute(stmt, *args, **kwargs):
        if "llm_audit_log" in str(stmt):
            return MockResult([50.5])
        return MockResult([r1, r2])
        
    mock_session.execute.side_effect = AsyncMock(side_effect=mock_execute)

    response = test_client.get(f"/api/workflows/{wf_id}/kpis")
    assert response.status_code == 200
    data = response.json()
    assert data["total_runs"] == 2
    assert data["success_rate_pct"] == 50.0  # 1 out of 2
    assert data["failure_breakdown"]["node_a"] == 1
    assert data["most_common_failure_step"] == "node_a"
    assert data["cost_usd_total"] == 50.5


@pytest.mark.asyncio
async def test_soft_delete_sets_archived_status(test_client, mock_session):
    wf_id = uuid.uuid4()
    wf_mock = WorkflowDefinition(
        id=wf_id, name="DeleteMe", description="D", created_at=datetime.now(timezone.utc), status="active"
    )
    
    mock_session.execute.return_value = MockResult([wf_mock])
    
    response = test_client.delete(f"/api/workflows/{wf_id}")
    assert response.status_code == 204
    assert wf_mock.status == "archived"
    mock_session.commit.assert_called_once()


@pytest.mark.asyncio
async def test_run_trace_returns_step_results(test_client, mock_session):
    run_id = uuid.uuid4()
    run_mock = WorkflowRun(
        id=run_id, workflow_id=uuid.uuid4(), status="completed", 
        created_at=datetime.now(timezone.utc), completed_at=datetime.now(timezone.utc),
        step_results_json={
            "n1": {"status": "completed", "duration_ms": 50},
            "n2": {"status": "completed", "duration_ms": 300} # n2 should be first in trace list since duration is longer
        }
    )
    
    mock_session.execute.return_value = MockResult([run_mock])
    
    response = test_client.get(f"/api/runs/{run_id}")
    assert response.status_code == 200
    data = response.json()
    
    assert len(data["step_results"]) == 2
    # Verify sorting by duration desc
    assert data["step_results"][0]["node_id"] == "n2"
    assert data["step_results"][1]["node_id"] == "n1"
