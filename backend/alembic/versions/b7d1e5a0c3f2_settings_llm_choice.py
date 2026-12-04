"""settings: AI provider and model chosen on the Settings page

Revision ID: b7d1e5a0c3f2
Revises: 86a934bc2976
Create Date: 2026-12-04 20:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'b7d1e5a0c3f2'
down_revision: Union[str, Sequence[str], None] = '86a934bc2976'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('settings', schema=None) as batch_op:
        batch_op.add_column(sa.Column('llm_provider', sa.String(length=32), nullable=True))
        batch_op.add_column(sa.Column('llm_model', sa.String(length=128), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('settings', schema=None) as batch_op:
        batch_op.drop_column('llm_model')
        batch_op.drop_column('llm_provider')
