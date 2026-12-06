"""LLD (low-level design) interview questions: content/lld/*.yaml -> lld_questions.

Unlike problems there is nothing to execute, so validation is structural:
every interview stage is described, the rubric covers exactly the categories
the scoring config uses, hints exist for levels 1-4, and the reference design
contains a Mermaid class diagram.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import models as m
from app.learning.config import get_config

# The stages the interview walks through, in order ("done" is the end state, not a stage).
STAGES = ("clarify", "classes", "relationships", "patterns", "new_requirement")
SLUG_RE = r"^[a-z0-9]+(-[a-z0-9]+)*$"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class StageSpec(_Strict):
    goal: str = Field(min_length=10)  # shown to the student
    interviewer_focus: list[str] = Field(min_length=2)  # what the interviewer probes (hidden)


class RubricSpec(_Strict):
    strong: str = Field(min_length=10)  # what a 4/4 answer looks like
    weak: str = Field(min_length=10)  # what a 0-1 answer looks like


class LldSpec(_Strict):
    slug: str = Field(pattern=SLUG_RE)
    title: str = Field(min_length=3)
    difficulty: Literal["easy", "medium", "hard"]
    target_minutes: int = Field(default=45, ge=15, le=120)
    prompt: str = Field(min_length=40)
    stages: dict[str, StageSpec]
    rubric: dict[str, RubricSpec]
    hints: dict[int, str]
    new_requirement: str = Field(min_length=20)
    reference_design: str = Field(min_length=100)

    @field_validator("prompt")
    @classmethod
    def _software_scope(cls, v: str) -> str:
        # Low-level design in interviews is software class design. Each prompt says so, so the
        # student doesn't spend the session on tables or screens, and the AI interviewer (which
        # reads the prompt) keeps them on classes too.
        text = " ".join(v.lower().split())
        if not re.search(r"\bclass(es)?\b", text) or not re.search(r"\bnot (a |the )?database\b", text) \
                or not re.search(r"\b(a|the) ui\b", text):
            raise ValueError("prompt must set the software scope: name the classes, and say "
                             "'not a database or a UI'")
        return v

    @field_validator("stages")
    @classmethod
    def _stages(cls, v: dict) -> dict:
        if set(v) != set(STAGES):
            raise ValueError(f"stages must be exactly {list(STAGES)}; got {sorted(v)}")
        return {k: v[k] for k in STAGES}  # canonical order

    @field_validator("rubric")
    @classmethod
    def _rubric(cls, v: dict) -> dict:
        cats = get_config().lld.rubric_categories
        if set(v) != set(cats):
            raise ValueError(f"rubric must cover exactly {cats}; got {sorted(v)}")
        return {k: v[k] for k in cats}

    @field_validator("hints")
    @classmethod
    def _hints(cls, v: dict) -> dict:
        if set(v) != {1, 2, 3, 4}:
            raise ValueError("hints must have levels 1, 2, 3 and 4")
        if any(len(t.strip()) < 10 for t in v.values()):
            raise ValueError("every hint needs real content")
        return dict(sorted(v.items()))

    @model_validator(mode="after")
    def _diagram(self) -> "LldSpec":
        if "```mermaid" not in self.reference_design or "classDiagram" not in self.reference_design:
            raise ValueError("reference_design must include a ```mermaid classDiagram block")
        return self


@dataclass
class LldReport:
    path: Path
    spec: LldSpec | None = None
    errors: list[str] = field(default_factory=list)
    sha256: str = ""

    @property
    def ok(self) -> bool:
        return self.spec is not None and not self.errors


def lld_files(content_dir: Path) -> list[Path]:
    return sorted((content_dir / "lld").glob("*.yaml"))


def validate_lld_file(path: Path) -> LldReport:
    raw = path.read_bytes()
    rep = LldReport(path=path, sha256=hashlib.sha256(raw).hexdigest())
    try:
        data = yaml.safe_load(raw.decode("utf-8"))
        rep.spec = LldSpec.model_validate(data)
    except (yaml.YAMLError, UnicodeDecodeError) as e:
        rep.errors.append(f"YAML: {e}")
        return rep
    except ValidationError as e:
        for err in e.errors():
            loc = ".".join(str(x) for x in err["loc"])
            rep.errors.append(f"{loc}: {err['msg']}")
        return rep
    expected = path.stem.split("-", 1)[-1] if path.stem[:4].isdigit() else path.stem
    if rep.spec.slug != expected:
        rep.errors.append(f"slug '{rep.spec.slug}' must match the filename ('{expected}')")
    return rep


def validate_lld_all(content_dir: Path, only: str | None = None) -> list[LldReport]:
    reps = [validate_lld_file(p) for p in lld_files(content_dir) if not only or only in p.name]
    seen: dict[str, Path] = {}
    for r in reps:
        if r.spec:
            if r.spec.slug in seen:
                r.errors.append(f"duplicate slug (also in {seen[r.spec.slug].name})")
            seen[r.spec.slug] = r.path
    return reps


@dataclass
class LldSyncSummary:
    added: list[str] = field(default_factory=list)
    updated: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    failed: list[LldReport] = field(default_factory=list)


def sync_lld(db: Session, content_dir: Path, force: bool = False, only: str | None = None) -> LldSyncSummary:
    """Upsert valid questions by slug. Rows are never deleted: sessions and
    review history point at them."""
    s = LldSyncSummary()
    existing = {q.slug: q for q in db.scalars(select(m.LldQuestion))}
    for rep in validate_lld_all(content_dir, only):
        if not rep.ok:
            s.failed.append(rep)
            continue
        spec = rep.spec
        assert spec is not None
        row = existing.get(spec.slug)
        if row is not None and row.content_hash == rep.sha256 and not force:
            s.unchanged.append(spec.slug)
            continue
        if row is None:
            row = m.LldQuestion(slug=spec.slug)
            db.add(row)
            s.added.append(spec.slug)
        else:
            s.updated.append(spec.slug)
        row.title = spec.title
        row.difficulty = spec.difficulty
        row.prompt_md = spec.prompt
        row.stages = {k: v.model_dump() for k, v in spec.stages.items()} | {"_target_minutes": spec.target_minutes}
        row.rubric = {k: v.model_dump() for k, v in spec.rubric.items()}
        row.hints = {str(k): v for k, v in spec.hints.items()}
        row.new_requirement_md = spec.new_requirement
        row.reference_design_md = spec.reference_design
        row.content_hash = rep.sha256
    db.commit()
    return s
