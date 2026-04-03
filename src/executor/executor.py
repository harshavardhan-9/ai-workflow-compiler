import uuid
import time
import json
from typing import Any, Dict, List, Set
from datetime import datetime, timezone

from src.parser.models import WorkflowDAG, WorkflowNode
from src.executor.models import ExecutionResult, StepResult, ExecutionStatus
from src.executor.handlers import execute_node
from src.database import AsyncSessionLocal, WorkflowRun
from sqlalchemy import update

class WorkflowExecutor:
    @staticmethod
    def _topological_sort(nodes: List[WorkflowNode]) -> List[WorkflowNode]:
        node_map = {n.node_id: n for n in nodes}
        in_degree = {n.node_id: 0 for n in nodes}
        graph = {n.node_id: [] for n in nodes}

        # Build graph and count in-degrees
        for node in nodes:
            for dep in node.depends_on:
                if dep in graph:
                    graph[dep].append(node.node_id)
                    in_degree[node.node_id] += 1

        queue = [n_id for n_id, deg in in_degree.items() if deg == 0]
        sorted_nodes = []

        while queue:
            current_id = queue.pop(0)
            sorted_nodes.append(node_map[current_id])

            for neighbor in graph[current_id]:
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    queue.append(neighbor)

        if len(sorted_nodes) != len(nodes):
            raise ValueError("Cycle detected or missing dependencies in workflow DAG")

        return sorted_nodes

    async def execute(self, workflow_id: uuid.UUID, dag: WorkflowDAG, run_context: Dict[str, Any]) -> ExecutionResult:
        run_id = uuid.uuid4()
        start_time = time.time()
        
        # Determine initial status
        overall_status = ExecutionStatus.completed
        step_results_dict: Dict[str, StepResult] = {}

        # Create the initial run record
        async with AsyncSessionLocal() as session:
            db_run = WorkflowRun(
                id=run_id,
                workflow_id=workflow_id,
                status=ExecutionStatus.waiting.value, # Initial state
                step_results_json={},
            )
            session.add(db_run)
            await session.commit()

        # Sort the nodes
        try:
            sorted_nodes = self._topological_sort(dag.nodes)
        except ValueError as e:
            overall_status = ExecutionStatus.failed
            return await self._finalize_run(run_id, workflow_id, overall_status, step_results_dict, start_time)

        context = dict(run_context)
        skipped_nodes: Set[str] = set()

        for node in sorted_nodes:
            # Check if any dependencies failed or were skipped
            deps_failed = any(
                dep in step_results_dict and step_results_dict[dep].status != ExecutionStatus.completed 
                for dep in node.depends_on
            )
            deps_skipped = any(dep in skipped_nodes for dep in node.depends_on)
            
            # For condition branching: if a dependency was a condition that evaluated to False, it completed but its output is False.
            # We skip nodes that depend on a False condition.
            deps_condition_false = any(
                dep in step_results_dict and 
                step_results_dict[dep].output is False and
                isinstance(step_results_dict[dep].output, bool)
                for dep in node.depends_on
            )

            if deps_failed or deps_skipped or deps_condition_false:
                skipped_nodes.add(node.node_id)
                continue

            # Execute
            step_result = await execute_node(node, context)
            step_results_dict[node.node_id] = step_result

            # Update context with output
            context[node.node_id] = step_result.output

            if step_result.status == ExecutionStatus.failed:
                overall_status = ExecutionStatus.failed
                break
            elif step_result.status == ExecutionStatus.waiting:
                overall_status = ExecutionStatus.waiting
                break

        return await self._finalize_run(run_id, workflow_id, overall_status, step_results_dict, start_time)

    async def _finalize_run(self, run_id: uuid.UUID, workflow_id: uuid.UUID, status: ExecutionStatus, 
                           step_results: Dict[str, StepResult], start_time: float) -> ExecutionResult:
        end_time = time.time()
        total_duration = (end_time - start_time) * 1000.0
        
        # Persist final state
        async with AsyncSessionLocal() as session:
            stmt = update(WorkflowRun).where(WorkflowRun.id == run_id).values(
                status=status.value,
                step_results_json={k: v.model_dump() for k, v in step_results.items()},
                completed_at=datetime.now(timezone.utc) if status in (ExecutionStatus.completed, ExecutionStatus.failed) else None
            )
            await session.execute(stmt)
            await session.commit()

        return ExecutionResult(
            run_id=run_id,
            workflow_id=workflow_id,
            status=status,
            step_results=step_results,
            total_duration_ms=total_duration
        )
