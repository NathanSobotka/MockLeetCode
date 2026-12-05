"""Load validated content into the database.

Only problems that pass validation are written. A problem whose file hash is
unchanged since the last sync is skipped (no sandbox runs) unless force=True.
Problems whose files disappeared are marked inactive (history is kept).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.content.validator import (
    ValidationReport,
    file_hash,
    load_concepts,
    problem_files,
    validate_file,
)
from app.db import models as m


@dataclass
class SyncSummary:
    added: list[str] = field(default_factory=list)
    updated: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    deactivated: list[str] = field(default_factory=list)
    failed: list[ValidationReport] = field(default_factory=list)
    warnings: dict[str, list[str]] = field(default_factory=dict)


def sync_concepts(db: Session, content_dir: Path) -> dict[str, int]:
    spec = load_concepts(content_dir)
    existing = {c.slug: c for c in db.scalars(select(m.Concept))}
    for c in spec.concepts:
        row = existing.get(c.slug)
        if row is None:
            row = m.Concept(slug=c.slug)
            db.add(row)
            existing[c.slug] = row
        row.name, row.tier, row.roadmap_order, row.description = c.name, c.tier, c.order, c.description
        row.track = c.track
        row.lesson_md = (content_dir / "lessons" / c.lesson).read_text(encoding="utf-8") if c.lesson else ""
    db.flush()
    ids = {slug: row.id for slug, row in existing.items()}
    db.execute(delete(m.ConceptPrereq))
    for c in spec.concepts:
        for p in c.prereqs:
            db.add(m.ConceptPrereq(concept_id=ids[c.slug], prereq_concept_id=ids[p]))
    db.flush()
    return ids


def file_number(path: Path) -> int | None:
    """0015-next-taller-building.yaml -> 15 (None if the name has no numeric prefix)."""
    head = path.stem.split("-", 1)[0]
    return int(head) if head.isdigit() else None


def _write_problem(db: Session, rep: ValidationReport, concept_ids: dict[str, int],
                   number: int | None = None) -> bool:
    spec = rep.spec
    assert spec is not None
    row = db.scalar(select(m.Problem).where(m.Problem.slug == spec.slug))
    is_new = row is None
    if row is None:
        row = m.Problem(slug=spec.slug)
        db.add(row)

    row.number = number
    row.title = spec.title
    row.difficulty = spec.difficulty
    row.kind = spec.kind
    row.source = spec.source
    row.leetcode_number = spec.leetcode.number if spec.leetcode else None
    row.leetcode_url = spec.leetcode.url if spec.leetcode else None
    row.lists = list(spec.lists)
    row.description_md = spec.description
    row.constraints_md = "\n".join(f"- {c}" for c in spec.constraints)
    row.examples = [e.model_dump() for e in spec.examples]
    row.signature = spec.signature_dict()
    row.starter_code = dict(spec.starter_code)
    row.comparator = spec.comparator_spec()
    row.expected_time = spec.complexity.time
    row.expected_space = spec.complexity.space
    row.time_limit_ms = spec.time_limit_ms
    row.mode = spec.mode
    row.mode_data = {
        k: v for k, v in {
            "bug": spec.bug.model_dump() if spec.bug else None,
            "refactor_goals": spec.refactor_goals or None,
            "pattern": spec.pattern,
            "structure_check": spec.structure_check,
        }.items() if v is not None
    }
    row.content_hash = rep.content_hash
    row.is_active = True
    db.flush()

    pid = row.id
    for table in (m.ProblemConcept, m.TestCase, m.ReferenceSolution, m.Hint):
        db.execute(delete(table).where(table.problem_id == pid))
    for i, slug in enumerate(spec.concepts):
        db.add(m.ProblemConcept(problem_id=pid, concept_id=concept_ids[slug], is_primary=(i == 0)))
    ordinal = 0
    for t in spec.tests.visible:
        db.add(m.TestCase(problem_id=pid, visibility="visible", ordinal=ordinal, input=t.input, expected=t.expected))
        ordinal += 1
    for t in spec.tests.hidden:
        db.add(m.TestCase(problem_id=pid, visibility="hidden", ordinal=ordinal, input=t.input, expected=t.expected))
        ordinal += 1
    for g in rep.generated:
        db.add(m.TestCase(problem_id=pid, visibility="hidden", ordinal=ordinal, input=g.input, expected=g.expected))
        ordinal += 1
    for lang, code in spec.reference_solution.items():
        db.add(m.ReferenceSolution(problem_id=pid, language=lang, code=code))
    for level, text in spec.hints.items():
        db.add(m.Hint(problem_id=pid, level=level, content_md=text))
    db.flush()
    return is_new


def sync_all(db: Session, content_dir: Path, mode: str | None = None, force: bool = False,
             only: str | None = None) -> SyncSummary:
    summary = SyncSummary()
    concept_ids = sync_concepts(db, content_dir)
    concept_slugs = set(concept_ids)
    # hash -> (slug, number): a dict lookup per file, and only three columns read.
    known = {h: (slug, num) for slug, h, num in db.execute(
        select(m.Problem.slug, m.Problem.content_hash, m.Problem.number))}
    seen_slugs: set[str] = set()

    for path in problem_files(content_dir):
        if only and only not in path.stem:
            continue
        known_slug, known_number = known.get(file_hash(path), (None, None))
        if known_slug and not force:
            # Content unchanged, but the file may have been renamed to a new number.
            if known_number != file_number(path):
                db.execute(update(m.Problem).where(m.Problem.slug == known_slug).values(number=file_number(path)))
            seen_slugs.add(known_slug)
            summary.unchanged.append(known_slug)
            continue
        rep = validate_file(path, concept_slugs, mode=mode)
        if rep.slug:
            seen_slugs.add(rep.slug)
        if rep.warnings and rep.slug:
            summary.warnings[rep.slug] = rep.warnings
        if not rep.ok:
            summary.failed.append(rep)
            continue
        is_new = _write_problem(db, rep, concept_ids, file_number(path))
        (summary.added if is_new else summary.updated).append(rep.slug or "")
        db.commit()

    if not only:
        gone = list(db.scalars(select(m.Problem.slug).where(
            m.Problem.is_active.is_(True), m.Problem.slug.not_in(seen_slugs))))
        if gone:
            db.execute(update(m.Problem).where(m.Problem.slug.in_(gone)).values(is_active=False))
        summary.deactivated += gone
    db.commit()
    return summary
