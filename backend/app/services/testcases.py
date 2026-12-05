"""The only way to read a problem's test cases.

Problem.test_cases is lazy="raise": generated hidden tests can be ~1 MB per problem, so
callers say exactly which rows they need. Opening a problem and Run need only the visible
tests (a handful of small rows); only Submit loads the hidden ones.
"""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import models as m


def load_tests(db: Session, problem_id: int, visibility: str | None = None) -> list[m.TestCase]:
    """In authoring order. content/sync.py numbers `ordinal` with one counter, visible tests
    first, so this is also "visible, then hidden" (Submit reports the first failure)."""
    q = select(m.TestCase).where(m.TestCase.problem_id == problem_id).order_by(m.TestCase.ordinal)
    if visibility:
        q = q.where(m.TestCase.visibility == visibility)
    return list(db.scalars(q))


def hidden_count(db: Session, problem_id: int) -> int:
    return db.scalar(select(func.count()).where(
        m.TestCase.problem_id == problem_id, m.TestCase.visibility == "hidden")) or 0
