"""Run and Submit: execute code, judge it, save the attempt, update progress."""
from __future__ import annotations

import asyncio
from dataclasses import asdict
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import models as m
from app.services import practice
from app.services.testcases import load_tests
from app.db.base import utcnow
from app.sandbox.checker import NO_EXPECTED, CaseResult, Judgement, judge
from app.sandbox.service import execute
from app.sandbox.types import Limits, RunRequest, Verdict


class ProblemNotFound(Exception):
    pass


def get_active_problem(db: Session, slug: str) -> m.Problem:
    p = db.scalar(select(m.Problem).where(m.Problem.slug == slug, m.Problem.is_active.is_(True)))
    if p is None:
        raise ProblemNotFound(slug)
    return p


def get_or_create_session(db: Session, problem: m.Problem, timed: bool = False) -> m.WorkSession:
    """The in-progress session for this problem, or a new one (`timed` only applies to a new one)."""
    ws = db.scalar(
        select(m.WorkSession)
        .where(m.WorkSession.problem_id == problem.id, m.WorkSession.status == "in_progress")
        .order_by(m.WorkSession.started_at.desc())
    )
    if ws is None:
        ws = m.WorkSession(problem_id=problem.id, timer_from_seconds=0 if timed else None)
        db.add(ws)
        db.flush()
    return ws


def touch_progress(db: Session, problem: m.Problem) -> m.ProblemProgress:
    prog = db.get(m.ProblemProgress, problem.id)
    if prog is None:
        prog = m.ProblemProgress(problem_id=problem.id)
        db.add(prog)
        db.flush()
    return prog


def problem_language(problem: m.Problem) -> str:
    """Database problems are written in SQL; everything else in Python."""
    return "sql" if problem.kind == "sql" else "python"


def _request(problem: m.Problem, language: str, code: str, inputs: list[dict]) -> RunRequest:
    return RunRequest(
        language=language,
        code=code,
        kind=problem.kind,
        entry=problem.signature.get("function") or problem.signature.get("class_name") or "",
        signature=problem.signature,
        inputs=inputs,
        limits=Limits(per_test_ms=problem.time_limit_ms),
    )


async def _reference_answers(db: Session, problem: m.Problem, inputs: list[dict]) -> list[Any]:
    """Expected outputs for custom inputs, from the reference solution."""
    lang = problem_language(problem)
    ref = db.get(m.ReferenceSolution, (problem.id, lang))
    if ref is None or not inputs:
        return [NO_EXPECTED] * len(inputs)
    out = await execute(_request(problem, lang, ref.code, inputs))
    j = judge(out, inputs, [NO_EXPECTED] * len(inputs), problem.comparator, problem.time_limit_ms)
    answers: list[Any] = []
    for c in j.cases:
        answers.append(c.actual if c.status == "passed" else NO_EXPECTED)
    return answers


def _case_dict(c: CaseResult, hidden: bool = False) -> dict:
    d = asdict(c)
    d["hidden"] = hidden
    return d


async def run_or_submit(
    db: Session,
    problem: m.Problem,
    code: str,
    language: str,
    mode: str,
    custom_inputs: list[dict] | None = None,
) -> dict:
    selected = load_tests(db, problem.id, "visible" if mode == "run" else None)
    inputs = [t.input for t in selected]
    expected: list[Any] = [t.expected for t in selected]
    hidden_flags = [t.visibility == "hidden" for t in selected]
    custom_flags = [False] * len(selected)
    custom = custom_inputs if mode == "run" and custom_inputs else []
    inputs += custom
    hidden_flags += [False] * len(custom)
    custom_flags += [True] * len(custom)

    # The user's code doesn't need the reference answers to run, only to be judged, so both
    # sandboxes start together: a custom Run takes max(user, reference) instead of the sum.
    user_run = execute(_request(problem, language, code, inputs))
    if custom:
        outcome, answers = await asyncio.gather(user_run, _reference_answers(db, problem, custom))
        expected += answers
    else:
        outcome = await user_run
    j: Judgement = judge(outcome, inputs, expected, problem.comparator, problem.time_limit_ms)

    # ---- persist ------------------------------------------------------------
    ws = get_or_create_session(db, problem)
    prog = touch_progress(db, problem)
    now = utcnow()
    prog.last_attempt_at = now
    prog.last_code, prog.code_saved_at = code, now
    prog.attempts_count += 1

    failing = None
    if j.first_failure is not None:
        f = j.first_failure
        failing = {
            "index": f.index,
            "input": f.input,
            "expected": f.expected,
            "actual": f.actual,
            "stdout": f.stdout,
            "error": f.error,
            "hidden": hidden_flags[f.index] if f.index < len(hidden_flags) else False,
            "custom": custom_flags[f.index] if f.index < len(custom_flags) else False,
        }

    case_dicts = []
    for c in j.cases:
        d = _case_dict(c, hidden_flags[c.index])
        d["custom"] = custom_flags[c.index]
        case_dicts.append(d)

    sub = m.Submission(
        session_id=ws.id,
        problem_id=problem.id,
        language=language,
        code=code,
        mode=mode,
        verdict=j.verdict.value,
        passed=j.passed,
        total=j.total,
        runtime_ms=j.runtime_ms,
        failing_case=failing,
        # Run results are kept in full; for submit only the visible cases are stored.
        results=case_dicts if mode == "run" else [d for d in case_dicts if not d["hidden"]],
    )
    if mode == "submit" and problem.mode != "solve":
        # Debug / refactor / pattern problems: the quality half of the score (host-side,
        # parse-only analysis; see services/practice.py).
        sub.quality = practice.quality(problem, code, j.verdict == Verdict.PASSED)
    db.add(sub)

    if mode == "submit" and j.verdict != Verdict.INTERNAL_ERROR:
        if j.verdict == Verdict.PASSED:
            prog.solve_count += 1
            if prog.first_solved_at is None:
                prog.first_solved_at = now
            if prog.status == "attempted":
                prog.status = "solved"
            if j.runtime_ms is not None and (prog.best_runtime_ms is None or j.runtime_ms < prog.best_runtime_ms):
                prog.best_runtime_ms = j.runtime_ms
        else:
            ws.failed_submissions += 1
    db.commit()

    # ---- response -----------------------------------------------------------
    if mode == "run":
        shown = case_dicts
    else:
        # Hidden cases are summarised; only the first failing one is revealed.
        shown = [d for d in case_dicts if not d["hidden"]]
    return {
        "submission_id": sub.id,
        "session_id": ws.id,
        "mode": mode,
        "verdict": j.verdict.value,
        "passed": j.passed,
        "total": j.total,
        "runtime_ms": j.runtime_ms,
        "message": j.message,
        "failing_case": failing,
        "cases": shown,
        "sandbox_mode": outcome.mode,
        "quality": sub.quality,
    }
