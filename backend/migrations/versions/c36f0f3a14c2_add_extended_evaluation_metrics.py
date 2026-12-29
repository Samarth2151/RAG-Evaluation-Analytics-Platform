"""add extended evaluation metrics

Revision ID: c36f0f3a14c2
Revises: 96130ed671fe
Create Date: 2026-12-29 22:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision: str = "c36f0f3a14c2"
down_revision: Union[str, Sequence[str], None] = "96130ed671fe"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    existing_columns = {
        column["name"]
        for column in inspect(op.get_bind()).get_columns("evaluation_results")
    }
    if "answer_correctness_score" not in existing_columns:
        op.add_column(
            "evaluation_results",
            sa.Column("answer_correctness_score", sa.Float(), nullable=True),
        )
    if "custom_metrics" not in existing_columns:
        op.add_column(
            "evaluation_results",
            sa.Column(
                "custom_metrics",
                sa.JSON(),
                server_default="{}",
                nullable=False,
            ),
        )


def downgrade() -> None:
    op.drop_column("evaluation_results", "custom_metrics")
    op.drop_column("evaluation_results", "answer_correctness_score")
