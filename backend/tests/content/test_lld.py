"""Every LLD question validates, and the validator rejects broken files."""
import copy
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from app.config import get_settings
from app.content.lld import LldSpec, lld_files, sync_lld, validate_lld_all, validate_lld_file
from app.learning.config import get_config

CONTENT = get_settings().content_dir
FILES = lld_files(CONTENT)


def test_seven_questions_present():
    slugs = {f.stem.split("-", 1)[1] for f in FILES}
    assert slugs == {"parking-lot", "elevator-system", "library-system", "vending-machine",
                     "rate-limiter", "lru-cache", "chess-game"}


@pytest.mark.parametrize("path", FILES, ids=[f.name for f in FILES])
def test_lld_file_valid(path: Path):
    rep = validate_lld_file(path)
    assert rep.ok, rep.errors
    assert list(rep.spec.rubric) == get_config().lld.rubric_categories


@pytest.fixture
def good():
    return yaml.safe_load(FILES[0].read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    "mutate,needle",
    [
        (lambda d: d["stages"].pop("patterns"), "stages must be exactly"),
        (lambda d: d["rubric"].pop("solid"), "rubric must cover exactly"),
        (lambda d: d["rubric"].update(extra={"strong": "x" * 20, "weak": "y" * 20}), "rubric must cover exactly"),
        (lambda d: d["hints"].pop(4), "hints must have levels"),
        (lambda d: d.update(reference_design=d["reference_design"].replace("classDiagram", "flowchart")), "mermaid"),
        (lambda d: d.update(slug="Bad Slug"), "slug"),
        (lambda d: d.update(surprise=True), "surprise"),
        (lambda d: d["stages"]["clarify"].update(interviewer_focus=["only one"]), "interviewer_focus"),
        (lambda d: d.update(prompt="Design the database tables for a parking garage. Ask questions first."), "software scope"),
    ],
)
def test_validator_rejects(good, mutate, needle):
    d = copy.deepcopy(good)
    mutate(d)
    with pytest.raises(ValidationError) as e:
        LldSpec.model_validate(d)
    assert needle in str(e.value)


def test_slug_must_match_filename(tmp_path, good):
    (tmp_path / "lld").mkdir()
    good["slug"] = "something-else"
    (tmp_path / "lld" / "0001-parking-lot.yaml").write_text(yaml.safe_dump(good), encoding="utf-8")
    rep = validate_lld_all(tmp_path)[0]
    assert not rep.ok and "must match the filename" in rep.errors[0]


def test_sync_is_idempotent(tmp_path):
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from app.config import BACKEND_DIR
    from app.db import models as m
    from app.db.session import make_engine

    engine = make_engine(f"sqlite:///{(tmp_path / 'lld.db').as_posix()}")
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")
    with Session(engine) as db:
        s1 = sync_lld(db, CONTENT)
        assert len(s1.added) == 7 and not s1.failed
        s2 = sync_lld(db, CONTENT)
        assert len(s2.unchanged) == 7 and not s2.added and not s2.updated
        q = db.scalar(select(m.LldQuestion).where(m.LldQuestion.slug == "parking-lot"))
        assert list(q.stages)[:5] == ["clarify", "classes", "relationships", "patterns", "new_requirement"]
        assert set(q.hints) == {"1", "2", "3", "4"} and "classDiagram" in q.reference_design_md
    engine.dispose()
