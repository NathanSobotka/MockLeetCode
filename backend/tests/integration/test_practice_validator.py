"""Phases 9-11: the validator enforces each mode's promise about the starter code (local sandbox)."""
from pathlib import Path

import yaml

from app.config import get_settings
from app.content.validator import validate_file

SRC = get_settings().content_dir / "problems" / "1001-shift-total.yaml"
CONCEPTS = {"debug-off-by-one", "arrays"}


def write(tmp_path: Path, **changes) -> Path:
    data = yaml.safe_load(SRC.read_text(encoding="utf-8"))
    data.update(changes)
    p = tmp_path / "1001-shift-total.yaml"
    p.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return p


def test_real_debug_problem_is_valid(tmp_path):
    rep = validate_file(write(tmp_path), CONCEPTS, mode="local")
    assert rep.ok, rep.errors


def test_debug_starter_without_a_real_bug_is_rejected(tmp_path):
    data = yaml.safe_load(SRC.read_text(encoding="utf-8"))
    rep = validate_file(write(tmp_path, starter_code=data["reference_solution"]), CONCEPTS, mode="local")
    assert any("passes every test" in e for e in rep.errors)


def test_refactor_starter_must_already_work(tmp_path):
    data = yaml.safe_load(SRC.read_text(encoding="utf-8"))
    del data["bug"]
    rep = validate_file(write(tmp_path, mode="refactor", bug=None, refactor_goals=["clearer"],
                              starter_code=data["starter_code"]), CONCEPTS, mode="local")
    assert any("refactor: the starter code must already work" in e for e in rep.errors)
