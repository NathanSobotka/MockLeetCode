from __future__ import annotations

from collections import Counter
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, load_only

from app.config import get_settings
from app.content.interview_prep import load_prep
from app.db import models as m
from app.db.base import utcnow
from app.db.session import get_db
from app.learning.schedule import end_of_today
from app.learning.service import user_tz
from app.sandbox.languages import LANGUAGES
from app.services.testcases import hidden_count, load_tests
from app.services.submissions import (
    get_active_problem,
    problem_language,
    run_or_submit,
    touch_progress,
)

router = APIRouter(prefix="/api")

# Fields of a problem-list row (plus concepts, status, starred, due).
LIST_COLUMNS = ("id", "number", "slug", "title", "difficulty", "source", "leetcode_url", "leetcode_number", "mode")

MAX_CODE_BYTES = 64 * 1024
MAX_CUSTOM_INPUTS = 10


def _concepts_by_problem(db: Session, ids: list[int]) -> dict[int, list[dict]]:
    out: dict[int, list[dict]] = {i: [] for i in ids}
    if not ids:
        return out
    rows = db.execute(
        select(m.ProblemConcept.problem_id, m.ProblemConcept.is_primary, m.Concept.slug, m.Concept.name)
        .join(m.Concept, m.Concept.id == m.ProblemConcept.concept_id)
        .where(m.ProblemConcept.problem_id.in_(ids))
        .order_by(m.ProblemConcept.is_primary.desc(), m.Concept.roadmap_order)
    )
    for pid, primary, slug, name in rows:
        out[pid].append({"slug": slug, "name": name, "primary": primary})
    return out


# ------------------------------------------------------------------ meta


@router.get("/meta")
def meta() -> dict:
    s = get_settings()
    return {
        "sandbox_mode": s.sandbox_mode,
        "languages": [{"key": l.key, "name": l.display_name, "monaco": l.monaco_id} for l in LANGUAGES.values()],
    }


@router.get("/concepts")
def list_concepts(db: Session = Depends(get_db)) -> list[dict]:
    counts = dict(
        db.execute(
            select(m.ProblemConcept.concept_id, func.count())
            .join(m.Problem, m.Problem.id == m.ProblemConcept.problem_id)
            .where(m.Problem.is_active.is_(True))
            .group_by(m.ProblemConcept.concept_id)
        ).all()
    )
    concepts = db.scalars(select(m.Concept).order_by(m.Concept.roadmap_order)).all()
    return [
        {
            "slug": c.slug,
            "name": c.name,
            "tier": c.tier,
            "order": c.roadmap_order,
            "description": c.description,
            "problem_count": counts.get(c.id, 0),
            "track": c.track,
            "has_lesson": bool(c.lesson_md),
        }
        for c in concepts
    ]


@router.get("/concepts/{slug}")
def get_concept(slug: str, db: Session = Depends(get_db)) -> dict:
    """The Learn page: a concept's lesson plus its practice problems, easiest first."""
    c = db.scalar(select(m.Concept).where(m.Concept.slug == slug))
    if c is None:
        raise HTTPException(404, f"Concept '{slug}' not found")
    order = {"easy": 0, "medium": 1, "hard": 2}
    rows = db.execute(
        select(m.Problem, func.coalesce(m.ProblemProgress.status, "new"))
        .join(m.ProblemConcept, m.ProblemConcept.problem_id == m.Problem.id)
        .outerjoin(m.ProblemProgress, m.ProblemProgress.problem_id == m.Problem.id)
        .where(m.ProblemConcept.concept_id == c.id, m.Problem.is_active.is_(True))
    ).all()
    rows.sort(key=lambda r: (order.get(r[0].difficulty, 3), r[0].number or 1_000_000))
    return {
        "slug": c.slug, "name": c.name, "track": c.track, "tier": c.tier, "description": c.description,
        "lesson_md": c.lesson_md,
        "problems": [{"slug": p.slug, "number": p.number, "title": p.title, "difficulty": p.difficulty,
                      "mode": p.mode, "status": st} for p, st in rows],
    }


# ------------------------------------------------------------------ problem list


STATUS = func.coalesce(m.ProblemProgress.status, "new")


def _summary_select():
    """Active problems with your status and star: the rows of the Problems and Interview Prep lists."""
    return (
        select(m.Problem, STATUS.label("status"), m.ProblemProgress.starred)
        .outerjoin(m.ProblemProgress, m.ProblemProgress.problem_id == m.Problem.id)
        .where(m.Problem.is_active.is_(True))
        # Only the list's columns: skip each problem's description, examples, signature, starter code.
        .options(load_only(*(getattr(m.Problem, c) for c in LIST_COLUMNS)))
    )


def _due_ids(db: Session):
    """Problems whose review is due by the end of today (your time zone)."""
    cutoff = end_of_today(utcnow(), user_tz(db))
    return select(m.ReviewItem.item_id).where(
        m.ReviewItem.item_type == "problem", m.ReviewItem.status == "active", m.ReviewItem.due_at < cutoff
    )


def _summaries(db: Session, rows) -> dict[int, dict]:
    """Problem id -> list row, for rows of _summary_select (concepts and due in one query each)."""
    ids = [p.id for p, _, _ in rows]
    concepts = _concepts_by_problem(db, ids)
    due = set(db.scalars(_due_ids(db).where(m.ReviewItem.item_id.in_(ids)))) if ids else set()
    return {
        p.id: {
            **{c: getattr(p, c) for c in LIST_COLUMNS if c != "id"},
            "concepts": concepts[p.id],
            "status": st,
            "starred": bool(star),
            "due": p.id in due,
        }
        for p, st, star in rows
    }


@router.get("/problems")
def list_problems(
    difficulty: list[str] = Query(default=[]),
    concept: list[str] = Query(default=[]),
    status: list[str] = Query(default=[]),
    source: str | None = None,
    starred: bool | None = None,
    mode: str | None = Query(default=None, pattern="^(solve|debug|refactor|pattern|sql)$"),
    q: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> dict:
    stmt = _summary_select()
    if difficulty:
        stmt = stmt.where(m.Problem.difficulty.in_(difficulty))
    if concept:
        stmt = stmt.where(
            m.Problem.id.in_(
                select(m.ProblemConcept.problem_id)
                .join(m.Concept, m.Concept.id == m.ProblemConcept.concept_id)
                .where(m.Concept.slug.in_(concept))
            )
        )
    if status:
        conds = []
        plain = [s for s in status if s in ("new", "attempted", "solved", "mastered")]
        if plain:
            conds.append(STATUS.in_(plain))
        if "due" in status:
            conds.append(m.Problem.id.in_(_due_ids(db)))
        if conds:
            stmt = stmt.where(or_(*conds))
    if source:
        stmt = stmt.where(m.Problem.source == source)
    if mode:
        stmt = stmt.where(m.Problem.mode == mode)
    if starred:
        stmt = stmt.where(m.ProblemProgress.starred.is_(True))
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(m.Problem.title.ilike(like), m.Problem.slug.ilike(like)))

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    # Problem-number order (as shown in the list); rows without a number go last.
    rows = db.execute(
        stmt.order_by(m.Problem.number.is_(None), m.Problem.number, m.Problem.id)
        .offset((page - 1) * page_size).limit(page_size)
    ).all()
    items = list(_summaries(db, rows).values())
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/interview-prep")
def interview_prep(db: Session = Depends(get_db)) -> dict:
    """The most commonly reported interview questions (content/interview_prep.yaml), most common
    first, each with the companies it's reported at and your progress on it."""
    prep = load_prep(get_settings().content_dir)
    rows = db.execute(_summary_select().where(m.Problem.slug.in_([e.slug for e in prep.problems]))).all()
    by_slug = {row["slug"]: row for row in _summaries(db, rows).values()}
    items = [
        by_slug[e.slug] | {"rank": rank, "companies": e.companies, "classic": e.classic}
        for rank, e in enumerate(prep.problems, 1)
        if e.slug in by_slug  # a problem that was removed from the content is skipped
    ]
    counts = Counter(c for it in items for c in it["companies"])
    return {
        "companies": [{"key": k, "name": name, "count": counts[k]}
                      for k, name in sorted(prep.companies.items(), key=lambda kv: -counts[kv[0]])],
        "items": items,
    }


# ------------------------------------------------------------------ one problem


@router.get("/problems/{slug}")
def get_problem(slug: str, db: Session = Depends(get_db)) -> dict:
    p = get_active_problem(db, slug)
    prog = db.get(m.ProblemProgress, p.id)
    visible = [{"input": t.input, "expected": t.expected} for t in load_tests(db, p.id, "visible")]
    # Never included: reference solution, hints, hidden tests.
    return {
        "number": p.number,
        "slug": p.slug,
        "title": p.title,
        "difficulty": p.difficulty,
        "kind": p.kind,
        "language": problem_language(p),
        "source": p.source,
        # Practice mode. Only the safe parts of mode_data: never the bug's location or the
        # structure-check code.
        "mode": p.mode,
        "refactor_goals": (p.mode_data or {}).get("refactor_goals", []),
        "pattern": (p.mode_data or {}).get("pattern"),
        "leetcode_url": p.leetcode_url,
        "leetcode_number": p.leetcode_number,
        "lists": p.lists,
        "concepts": _concepts_by_problem(db, [p.id])[p.id],
        "description_md": p.description_md,
        "constraints_md": p.constraints_md,
        "examples": p.examples,
        "signature": p.signature,
        "starter_code": p.starter_code,
        "time_limit_ms": p.time_limit_ms,
        "visible_tests": visible,
        "hidden_test_count": hidden_count(db, p.id),
        "progress": {
            "status": prog.status if prog else "new",
            "starred": prog.starred if prog else False,
            "notes_md": prog.notes_md if prog else "",
            "last_code": prog.last_code if prog else None,
            "code_saved_at": prog.code_saved_at.isoformat() if prog and prog.code_saved_at else None,
            "attempts_count": prog.attempts_count if prog else 0,
            "solve_count": prog.solve_count if prog else 0,
        },
    }


class RunBody(BaseModel):
    code: str = Field(max_length=MAX_CODE_BYTES)
    language: str = "python"
    custom_inputs: list[dict] = Field(default_factory=list, max_length=MAX_CUSTOM_INPUTS)


class SubmitBody(BaseModel):
    code: str = Field(max_length=MAX_CODE_BYTES)
    language: str = "python"


def _check_language(language: str, p: m.Problem | None = None) -> None:
    if language not in LANGUAGES:
        raise HTTPException(400, f"Unsupported language '{language}'")
    if p is not None and language != problem_language(p):
        raise HTTPException(400, f"This problem is solved in {problem_language(p).upper()}, not {language}")


def _check_custom_inputs(p: m.Problem, inputs: list[dict]) -> None:
    if p.kind == "class":
        for i, inp in enumerate(inputs):
            if set(inp) != {"operations", "arguments"}:
                raise HTTPException(422, f"Custom input {i + 1} needs 'operations' and 'arguments'")
        return
    if p.kind == "sql":  # one key per table, each a list of rows
        names = set(p.signature.get("tables") or {})
    else:
        names = {prm["name"] for prm in p.signature.get("params", [])}
    for i, inp in enumerate(inputs):
        if set(inp) != names:
            raise HTTPException(
                422, f"Custom input {i + 1} must have exactly these keys: {', '.join(sorted(names))}"
            )


@router.post("/problems/{slug}/run")
async def run_code(slug: str, body: RunBody, db: Session = Depends(get_db)) -> dict:
    p = get_active_problem(db, slug)
    _check_language(body.language, p)
    _check_custom_inputs(p, body.custom_inputs)
    return await run_or_submit(db, p, body.code, body.language, "run", body.custom_inputs)


@router.post("/problems/{slug}/submit")
async def submit_code(slug: str, body: SubmitBody, db: Session = Depends(get_db)) -> dict:
    p = get_active_problem(db, slug)
    _check_language(body.language, p)
    return await run_or_submit(db, p, body.code, body.language, "submit")


@router.get("/problems/{slug}/submissions")
def list_submissions(
    slug: str, mode: Literal["run", "submit"] | None = None, limit: int = Query(50, le=200),
    db: Session = Depends(get_db),
) -> list[dict]:
    p = get_active_problem(db, slug)
    stmt = select(m.Submission).where(m.Submission.problem_id == p.id)
    if mode:
        stmt = stmt.where(m.Submission.mode == mode)
    subs = db.scalars(stmt.order_by(m.Submission.created_at.desc()).limit(limit))
    return [
        {
            "id": s.id,
            "mode": s.mode,
            "verdict": s.verdict,
            "passed": s.passed,
            "total": s.total,
            "runtime_ms": s.runtime_ms,
            "language": s.language,
            "code": s.code,
            "created_at": s.created_at.isoformat(),
        }
        for s in subs
    ]


class CodeDraft(BaseModel):
    code: str = Field(max_length=MAX_CODE_BYTES)


@router.put("/problems/{slug}/code")
def save_code(slug: str, body: CodeDraft, db: Session = Depends(get_db)) -> dict:
    """Editor autosave: keeps your code in the database, so it survives closing the browser,
    clearing its storage, or restarting the servers. The editor sends it a moment after you stop
    typing and when you leave the page; untouched starter code is never sent."""
    prog = touch_progress(db, get_active_problem(db, slug))
    prog.last_code, prog.code_saved_at = body.code, utcnow()
    db.commit()
    return {"code_saved_at": prog.code_saved_at.isoformat()}


class ProgressPatch(BaseModel):
    starred: bool | None = None
    notes_md: str | None = Field(default=None, max_length=20000)


@router.patch("/problems/{slug}/progress")
def patch_progress(slug: str, body: ProgressPatch, db: Session = Depends(get_db)) -> dict:
    p = get_active_problem(db, slug)
    prog = touch_progress(db, p)
    if body.starred is not None:
        prog.starred = body.starred
    if body.notes_md is not None:
        prog.notes_md = body.notes_md
    db.commit()
    return {"starred": prog.starred, "notes_md": prog.notes_md, "status": prog.status}
