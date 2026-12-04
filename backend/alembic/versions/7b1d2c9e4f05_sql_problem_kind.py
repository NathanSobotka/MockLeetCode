"""sql problem kind (Databases track)

Revision ID: 7b1d2c9e4f05
Revises: 3920e333ea25
Create Date: 2026-12-04 15:10:00

Autogenerate does not compare CHECK constraints, so this one is hand-written: it widens
ck_problems_kind from (function, class) to (function, class, sql).
"""
from typing import Sequence, Union

from alembic import op

revision: str = "7b1d2c9e4f05"
down_revision: Union[str, Sequence[str], None] = "3920e333ea25"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("problems", schema=None) as batch_op:
        batch_op.drop_constraint("kind", type_="check")  # naming convention -> ck_problems_kind
        batch_op.create_check_constraint("kind", "kind IN ('function', 'class', 'sql')")


def downgrade() -> None:
    # The narrower constraint can't hold SQL problems. Deleting them would also delete your
    # attempts at them, so refuse instead and let you decide.
    n = op.get_bind().exec_driver_sql("SELECT COUNT(*) FROM problems WHERE kind = 'sql'").scalar()
    if n:
        raise RuntimeError(f"{n} SQL problems exist; remove them before downgrading past 7b1d2c9e4f05")
    with op.batch_alter_table("problems", schema=None) as batch_op:
        batch_op.drop_constraint("kind", type_="check")  # naming convention -> ck_problems_kind
        batch_op.create_check_constraint("kind", "kind IN ('function', 'class')")
