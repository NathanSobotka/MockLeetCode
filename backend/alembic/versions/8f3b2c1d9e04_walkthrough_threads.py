"""walkthrough threads: kind 'walk', level up to 10

Revision ID: 8f3b2c1d9e04
Revises: 55ad54784b40
Create Date: 2026-12-04

Check constraints are invisible to autogenerate, so this one is hand-written.
"""
from typing import Sequence, Union

from alembic import op

revision: str = "8f3b2c1d9e04"
down_revision: Union[str, Sequence[str], None] = "55ad54784b40"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("help_threads", schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f("ck_help_threads_kind"), type_="check")
        batch_op.drop_constraint(batch_op.f("ck_help_threads_level"), type_="check")
        batch_op.create_check_constraint("kind", "kind IN ('help', 'tutor', 'walk')")
        batch_op.create_check_constraint("level", "current_level BETWEEN 0 AND 10")


def downgrade() -> None:
    op.execute("DELETE FROM help_threads WHERE kind = 'walk'")
    with op.batch_alter_table("help_threads", schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f("ck_help_threads_kind"), type_="check")
        batch_op.drop_constraint(batch_op.f("ck_help_threads_level"), type_="check")
        batch_op.create_check_constraint("kind", "kind IN ('help', 'tutor')")
        batch_op.create_check_constraint("level", "current_level BETWEEN 0 AND 5")
