import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import BACKEND_DIR, get_settings
from app.content.sync import sync_all
from app.db import models as m
from app.db.session import make_engine


@pytest.fixture
def db(tmp_path):
    """A fresh SQLite database built by running the real Alembic migrations."""
    url = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"
    engine = make_engine(url)
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")
    with Session(engine) as session:
        yield session
    engine.dispose()


def test_migrations_match_models(tmp_path):
    """Autogenerate against a migrated DB must find no differences."""
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    from app.db.base import Base

    url = f"sqlite:///{(tmp_path / 'check.db').as_posix()}"
    engine = make_engine(url)
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")
    with engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    engine.dispose()
    assert diff == []


@pytest.mark.sandbox
def test_sync_loads_problems_and_skips_unchanged(db):
    content = get_settings().content_dir
    s = sync_all(db, content, mode="local", only="pair-to-target")
    assert s.added == ["pair-to-target"] and not s.failed

    p = db.scalar(select(m.Problem).where(m.Problem.slug == "pair-to-target"))
    assert p.difficulty == "easy" and p.is_active
    n_tests = db.scalar(select(func.count()).select_from(m.TestCase).where(m.TestCase.problem_id == p.id))
    # 3 visible + 9 hand-written hidden + 20 generated
    assert n_tests == 32
    primary = db.scalar(
        select(m.Concept.slug).join(m.ProblemConcept).where(
            m.ProblemConcept.problem_id == p.id, m.ProblemConcept.is_primary.is_(True)
        )
    )
    assert primary == "two-pointers"
    assert db.scalar(select(func.count()).select_from(m.Hint).where(m.Hint.problem_id == p.id)) == 4
    assert db.get(m.ReferenceSolution, (p.id, "python")) is not None

    again = sync_all(db, content, mode="local", only="pair-to-target")
    assert again.unchanged == ["pair-to-target"] and not again.added


def test_file_number_from_name():
    from pathlib import Path as P
    from app.content.sync import file_number
    assert file_number(P("0015-next-taller-building.yaml")) == 15
    assert file_number(P("0505-matrix-diagonal-sum.yaml")) == 505
    assert file_number(P("scratch.yaml")) is None
