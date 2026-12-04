"""work_sessions.timer_from_seconds: optional timer

Revision ID: c4a9f2d81e37
Revises: b7d1e5a0c3f2
Create Date: 2026-12-04 21:30:00

Existing sessions were all timed, so they get 0 (timed from the start).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c4a9f2d81e37'
down_revision: Union[str, Sequence[str], None] = 'b7d1e5a0c3f2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('work_sessions', schema=None) as batch_op:
        batch_op.add_column(sa.Column('timer_from_seconds', sa.Integer(), nullable=True))
    op.execute("UPDATE work_sessions SET timer_from_seconds = 0")


def downgrade() -> None:
    with op.batch_alter_table('work_sessions', schema=None) as batch_op:
        batch_op.drop_column('timer_from_seconds')
