"""add persistent background jobs

Revision ID: 96130ed671fe
Revises: 1ae1058a0561
Create Date: 2026-12-29 17:52:20.978739

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '96130ed671fe'
down_revision: Union[str, Sequence[str], None] = '1ae1058a0561'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    if "background_jobs" in sa.inspect(op.get_bind()).get_table_names():
        return
    op.create_table('background_jobs',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('job_type', sa.String(length=40), nullable=False),
    sa.Column('status', sa.String(length=20), server_default='pending', nullable=False),
    sa.Column('payload', sa.JSON(), server_default='{}', nullable=False),
    sa.Column('deduplication_key', sa.String(length=512), nullable=True),
    sa.Column('progress', sa.Integer(), server_default='0', nullable=False),
    sa.Column('message', sa.String(length=255), server_default='Queued', nullable=False),
    sa.Column('result', sa.JSON(), nullable=True),
    sa.Column('error_message', sa.Text(), nullable=True),
    sa.Column('attempt_count', sa.Integer(), server_default='0', nullable=False),
    sa.Column('worker_id', sa.String(length=64), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('heartbeat_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("status IN ('pending', 'running', 'completed', 'failed', 'cancelled')", name=op.f('ck_background_jobs_valid_status')),
    sa.CheckConstraint('attempt_count >= 0', name=op.f('ck_background_jobs_nonnegative_attempt_count')),
    sa.CheckConstraint('progress >= 0 AND progress <= 100', name=op.f('ck_background_jobs_valid_progress')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_background_jobs'))
    )
    with op.batch_alter_table('background_jobs', schema=None) as batch_op:
        batch_op.create_index('ix_background_jobs_status_created', ['status', 'created_at'], unique=False)
        batch_op.create_index('uq_background_jobs_active_dedupe', ['deduplication_key'], unique=True, sqlite_where=sa.text("deduplication_key IS NOT NULL AND status IN ('pending', 'running')"))



def downgrade() -> None:
    """Downgrade schema."""
    connection = op.get_bind()
    if connection.scalar(sa.text("SELECT COUNT(*) FROM background_jobs")):
        raise RuntimeError(
            "Background jobs exist; refusing to drop their persisted results."
        )
    with op.batch_alter_table('background_jobs', schema=None) as batch_op:
        batch_op.drop_index('uq_background_jobs_active_dedupe', sqlite_where=sa.text("deduplication_key IS NOT NULL AND status IN ('pending', 'running')"))
        batch_op.drop_index('ix_background_jobs_status_created')

    op.drop_table('background_jobs')
