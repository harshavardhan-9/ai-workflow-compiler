"""Create index for workflow_runs created_at

Revision ID: 005
Revises: 004
Create Date: 2026-04-03 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


revision: str = "005"
down_revision: Union[str, None] = "004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Adding missing index on workflow_runs.created_at
    # The other required indexes already exist from migrations 003 and 004
    op.create_index(
        "ix_workflow_runs_created_at",
        "workflow_runs",
        ["created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_workflow_runs_created_at", table_name="workflow_runs")
