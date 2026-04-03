import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from src.database import WorkflowDefinition, get_session
from src.parser.models import WorkflowDAG
from src.parser.parser import WorkflowParser

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/workflows", tags=["workflows"])


class ParseRequest(BaseModel):
    description: str
    name: str


class ParseResponse(BaseModel):
    id: uuid.UUID
    name: str
    description: str
    dag: WorkflowDAG
    created_at: datetime
    status: str


@router.post(
    "/parse",
    response_model=ParseResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Parse a natural-language workflow description into a DAG",
)
async def parse_workflow(
    body: ParseRequest,
    session: AsyncSession = Depends(get_session),
) -> ParseResponse:
    parser = WorkflowParser()

    try:
        dag = await parser.parse(body.description)
    except ValueError as exc:
        logger.error("Workflow parsing failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    record = WorkflowDefinition(
        id=uuid.uuid4(),
        name=body.name,
        description=body.description,
        dag_json=dag.model_dump(mode="json"),
        created_at=datetime.now(timezone.utc),
        status="active",
    )
    session.add(record)
    await session.commit()
    await session.refresh(record)

    return ParseResponse(
        id=record.id,
        name=record.name,
        description=record.description,
        dag=dag,
        created_at=record.created_at,
        status=record.status,
    )
