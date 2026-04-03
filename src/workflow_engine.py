import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.config import Settings
from src.database import WorkflowDefinition
from src.executor.executor import WorkflowExecutor
from src.executor.models import ExecutionResult
from src.parser.parser import WorkflowParser


class WorkflowEngine:
    """High-level orchestrator: parse → persist → execute in a single async call."""

    def __init__(self, settings: Settings, session_factory: async_sessionmaker) -> None:
        self._settings = settings
        self._session_factory = session_factory

    async def run_from_description(
        self,
        description: str,
        name: str,
        run_context: dict | None = None,
    ) -> ExecutionResult:
        """Parse a plain-English description, persist the DAG, and execute it.

        Args:
            description: Natural-language workflow description.
            name: Human-readable name for the workflow.
            run_context: Optional key/value pairs injected into step execution.

        Returns:
            ExecutionResult with per-step outcomes and overall status.

        Raises:
            ValueError: If the parser fails after all retries.
        """
        if run_context is None:
            run_context = {}

        # 1. Parse description → WorkflowDAG
        parser = WorkflowParser(api_key=self._settings.openai_api_key)
        dag = await parser.parse(description)

        # 2. Persist WorkflowDefinition and obtain a stable workflow_id
        workflow_id = uuid.uuid4()
        async with self._session_factory() as session:
            record = WorkflowDefinition(
                id=workflow_id,
                name=name,
                description=description,
                dag_json=dag.model_dump(mode="json"),
                created_at=datetime.now(timezone.utc),
                status="active",
            )
            session.add(record)
            await session.commit()

        # 3. Execute the DAG
        executor = WorkflowExecutor()
        return await executor.execute(workflow_id, dag, run_context)
