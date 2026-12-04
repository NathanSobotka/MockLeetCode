"""AI coaching: code review after an accepted Submit, and level-gated Need Help.

Correctness is decided only by the tests (app.sandbox.checker). The model is
told the verdict and coaches around it; it never grades.

Need Help gating: what the model can say is limited by what it is *given*.
    level 1-4: problem + the author's hints for levels 1..level
    level 5:   + the reference solution, only after an explicit confirmation
"""
from __future__ import annotations

import json
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import models as m
from app.db.base import utcnow
from app.llm.provider import get_provider

MAX_LEVEL = 5
MAX_QUESTION_CHARS = 2000
MAX_CODE_CHARS = 64 * 1024

LEVELS = {
    1: ("Questions", "Ask 2-3 guiding questions that help the student see the key insight themselves. "
                     "Do not state the approach, the data structure, or the algorithm."),
    2: ("Nudge", "Give one concrete nudge toward the right idea (for example which observation or data "
                 "structure matters), in at most a few sentences. Do not give steps or code."),
    3: ("Steps", "Explain the approach as short numbered steps and walk through a small numeric example "
                 "by hand. No code and no pseudocode."),
    4: ("Pseudocode", "Give language-neutral pseudocode for the approach and explain each part briefly. "
                      "Do not write Python."),
    5: ("Solution", "Show a complete, clean Python solution based on the reference, explain why it works, "
                    "and state its time and space complexity."),
}


class CoachError(Exception):
    def __init__(self, message: str, status: int = 409, code: str = "invalid"):
        super().__init__(message)
        self.status = status
        self.code = code


# ------------------------------------------------------------------ shared context


def _problem_text(p: m.Problem) -> str:
    sig = p.signature or {}
    examples = "\n".join(
        f"- input: {json.dumps(e.get('input'))} -> output: {json.dumps(e.get('output'))}"
        for e in (p.examples or [])
    )
    if p.kind == "class":
        shape = f"Design problem: implement class `{sig.get('class', '')}`."
    else:
        params = ", ".join(f"{x['name']}: {x['type']}" for x in sig.get("params", []))
        shape = f"Function: {sig.get('function', '')}({params}) -> {sig.get('returns', '')}"
    return (
        f"# {p.title} ({p.difficulty})\n\n{p.description_md.strip()}\n\n"
        f"Constraints:\n{(p.constraints_md or '').strip()}\n\n{shape}\n\nExamples:\n{examples}"
        + _mode_text(p)
    )


def _mode_text(p: m.Problem) -> str:
    """What kind of practice this is (Phases 9-11). Never includes the bug's location."""
    data, start = p.mode_data or {}, (p.starter_code or {}).get("python", "")
    if p.mode == "debug":
        return ("\n\nMODE: DEBUGGING. The student was given the program below, which contains a planted bug, "
                "and must find and fix it with a small, focused change (not a rewrite). Coach the *process*: "
                "reproduce with a small input, read the error or compare expected vs actual, trace, locate.\n"
                f"Buggy program as given:\n```python\n{start}\n```")
    if p.mode == "refactor":
        goals = "\n".join(f"- {g}" for g in data.get("refactor_goals", []))
        return ("\n\nMODE: REFACTORING. The program below already works. The student must restructure it "
                "WITHOUT changing behaviour (the tests check that) so it is clearer and easier to change.\n"
                f"Refactoring goals:\n{goals}\nOriginal program:\n```python\n{start}\n```")
    if p.mode == "pattern":
        return (f"\n\nMODE: DESIGN PATTERN. The student must implement this using the "
                f"{str(data.get('pattern', '?')).replace('-', ' ')} pattern; tests check behaviour, and the "
                "design itself is reviewed.")
    return ""


def _reference(db: Session, problem_id: int, language: str | None = None) -> str:
    """The reference solution. Each problem has one, in its own language (Python, or SQL for
    the Databases track), so with no language given any stored reference is returned."""
    stmt = select(m.ReferenceSolution.code).where(m.ReferenceSolution.problem_id == problem_id)
    if language:
        stmt = stmt.where(m.ReferenceSolution.language == language)
    return db.scalar(stmt.limit(1)) or ""


def _failing_text(fc: dict | None) -> str:
    if not fc:
        return "none"
    parts = [f"input: {json.dumps(fc.get('input'))}"]
    for k in ("expected", "actual"):
        if k in fc and fc[k] is not None:
            parts.append(f"{k}: {json.dumps(fc[k])}")
    if fc.get("error"):
        parts.append(f"error: {str(fc['error'])[:1500]}")
    if fc.get("stdout"):
        parts.append(f"printed: {str(fc['stdout'])[:500]}")
    return "\n".join(parts)


# ------------------------------------------------------------------ code review

REVIEW_SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string"},
        "complexity": {
            "type": "object",
            "properties": {
                "your_time": {"type": "string"},
                "your_space": {"type": "string"},
                "best_time": {"type": "string"},
                "best_space": {"type": "string"},
                "rating": {"type": "string", "enum": ["optimal", "near_optimal", "suboptimal"]},
                "explanation": {"type": "string"},
            },
            "required": ["your_time", "your_space", "best_time", "best_space", "rating", "explanation"],
            "additionalProperties": False,
        },
        "strengths": {"type": "array", "items": {"type": "string"}},
        "improvements": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "area": {"type": "string", "enum": ["efficiency", "readability", "naming", "edge_cases", "style"]},
                    "issue": {"type": "string"},
                    "suggestion": {"type": "string"},
                },
                "required": ["area", "issue", "suggestion"],
                "additionalProperties": False,
            },
        },
        "better_approach": {
            "type": "object",
            "properties": {
                "needed": {"type": "boolean"},
                "idea": {"type": "string"},
                "worked_example": {"type": "string"},
            },
            "required": ["needed", "idea", "worked_example"],
            "additionalProperties": False,
        },
    },
    "required": ["summary", "complexity", "strengths", "improvements", "better_approach"],
    "additionalProperties": False,
}

REVIEW_SYSTEM = """You are a senior engineer coaching a student who is preparing for coding interviews.
The student's solution has ALREADY been judged by automated tests; that verdict is final. Do not
question or re-judge correctness. Your job is to coach on quality and efficiency.

Write for a student: plain language, specific to THEIR code (quote short snippets), no filler praise.
- complexity: analyse the student's actual code. best_* is the best known complexity for this problem
  (the expected complexity given to you). rating "optimal" only if both match the best.
- strengths: 1-4 concrete things done well.
- improvements: 0-5 specific, actionable suggestions; each names the line or construct involved.
  Skip categories with nothing real to say. Don't invent problems.
- better_approach: needed=false (idea and worked_example empty strings) if the solution is already
  optimal. Otherwise explain the better idea and walk through a small numeric example step by step
  (show the state after each step), in markdown. Do not paste a full solution.
- summary: two sentences at most.
Use markdown inside strings where it helps (inline code, short lists)."""


# ---- Phases 9-11: rubric reviews for debug / refactor / pattern problems -------------------
# Each category is scored 0-4 like the LLD grader. The rubric percentage is combined with
# the host-side measurement (lines changed / metrics / structure check) into one score.

RUBRICS: dict[str, dict[str, str]] = {
    "debug": {
        "root_cause": "fixed the actual cause of the bug, not a symptom patch or a special case for one input",
        "minimal_change": "changed only what was needed and kept the original structure",
        "robustness": "the fix holds for edge cases (empty, single element, boundaries) and adds no new bug",
    },
    "refactor": {
        "readability": "a newcomer can follow the code quickly; flow is obvious",
        "structure": "small focused functions, shallow nesting, clear separation of steps",
        "naming": "names say what things are and do; no unexplained abbreviations or one-letter names",
        "duplication": "repeated logic is gone; each rule lives in one place",
        "goals": "the listed refactoring goals are met",
    },
    "pattern": {
        "pattern_fit": "the named pattern is applied correctly and idiomatically for Python",
        "responsibilities": "each class has one clear job and depends on abstractions, not concrete classes",
        "extensibility": "adding a new variant means adding code, not editing existing classes",
        "readability": "the design is easy to follow; no needless layers",
    },
}

RUBRIC_SYSTEM = """You review a student's practice submission. The automated tests ALREADY PASSED: behaviour is
correct, so do not judge correctness. Score each rubric category 0-4 using only evidence in the student's
code: 4 = excellent, 3 = good with minor gaps, 2 = partial, 1 = weak, 0 = not addressed.
Each reason: 1-2 sentences pointing at the student's code (quote short snippets).
summary: 2-3 sentences for a student. strengths: 1-4 items. improvements: 1-5 concrete, actionable items.
The reference solution is for calibration only: different but sound approaches deserve full marks."""


def _rubric_review(provider, p: m.Problem, sub: m.Submission, problem_block: str) -> dict:
    from app.services import practice
    from app.services.lld import grading_schema

    cats = RUBRICS[p.mode]
    measured = sub.quality or {}
    rubric = "\n".join(f"- {k}: {v}" for k, v in cats.items())
    user = f"{problem_block}\n\nRubric categories:\n{rubric}\n\nAutomatic measurements: {json.dumps(measured)}"
    data = provider.json(RUBRIC_SYSTEM, [{"role": "user", "content": user}], grading_schema(list(cats)),
                         effort="medium")
    pct = sum(int(data["scores"][c]["score"]) for c in cats) / (4 * len(cats))
    # Fold the rubric into the submission's quality report so the score shows everywhere.
    sub.quality = {**measured, "rubric_pct": round(pct, 3), "score": practice.final_score(p.mode, measured, pct)}
    return {"kind": "rubric", "mode": p.mode, "categories": cats, **data}


def review_submission(db: Session, submission_id: int, force: bool = False) -> m.CodeReview:
    sub = db.get(m.Submission, submission_id)
    if sub is None:
        raise CoachError("Submission not found", 404, "not_found")
    if sub.mode != "submit" or sub.verdict != "passed":
        raise CoachError(
            "Code review is for accepted submissions. While you're still stuck, use Need Help instead.",
            409, "not_accepted",
        )
    existing = db.scalar(select(m.CodeReview).where(m.CodeReview.submission_id == sub.id))
    if existing and not force:
        return existing

    p = db.get(m.Problem, sub.problem_id)
    assert p is not None
    user = (
        f"{_problem_text(p)}\n\n"
        f"Expected (best) complexity: time {p.expected_time}, space {p.expected_space}\n\n"
        f"Reference solution (for your comparison only; do not reveal it verbatim):\n"
        f"```\n{_reference(db, p.id, sub.language)}\n```\n\n"
        f"Test verdict (final): PASSED {sub.passed}/{sub.total} tests"
        + (f", slowest test {sub.runtime_ms:.0f} ms" if sub.runtime_ms is not None else "")
        + f"\n\nStudent's {sub.language} code:\n```{sub.language}\n{sub.code}\n```"
        + ("\n\nThis is a SQL (SQLite) problem. For complexity, describe the query's cost over the "
           "table sizes (full scans, joins, sorts, correlated subqueries that run once per row) in "
           "big-O. In improvements prefer readable set-based SQL (joins, GROUP BY, window functions, "
           "CTEs) over row-by-row correlated subqueries." if p.kind == "sql" else "")
    )
    provider = get_provider()
    if p.mode in RUBRICS:
        data = _rubric_review(provider, p, sub, user)
    else:
        data = provider.json(REVIEW_SYSTEM, [{"role": "user", "content": user}], REVIEW_SCHEMA, effort="medium")
    if existing:
        existing.review = data
        existing.model = provider.model
        existing.created_at = utcnow()
        row = existing
    else:
        row = m.CodeReview(submission_id=sub.id, model=provider.model, review=data)
        db.add(row)
    db.commit()
    return row


# ------------------------------------------------------------------ need help


@dataclass
class HelpState:
    thread: m.HelpThread | None
    messages: list[m.HelpMessage]
    max_level: int = MAX_LEVEL


def _session(db: Session, session_id: int) -> m.WorkSession:
    ws = db.get(m.WorkSession, session_id)
    if ws is None:
        raise CoachError("Session not found", 404, "not_found")
    return ws


def _thread(db: Session, session_id: int, kind: str = "help") -> m.HelpThread | None:
    return db.scalar(select(m.HelpThread).where(m.HelpThread.session_id == session_id, m.HelpThread.kind == kind))


def _messages(db: Session, thread_id: int) -> list[m.HelpMessage]:
    return list(db.scalars(select(m.HelpMessage).where(m.HelpMessage.thread_id == thread_id).order_by(m.HelpMessage.id)))


def get_help(db: Session, session_id: int) -> HelpState:
    _session(db, session_id)
    t = _thread(db, session_id)
    return HelpState(t, _messages(db, t.id) if t else [])


def help_system_prompt(db: Session, problem: m.Problem, level: int) -> str:
    """Everything the model may know at this level, and nothing more."""
    hints = list(db.scalars(
        select(m.Hint).where(m.Hint.problem_id == problem.id, m.Hint.level <= min(level, 4)).order_by(m.Hint.level)
    ))
    hint_text = "\n".join(f"[hint level {h.level}] {h.content_md.strip()}" for h in hints) or "(none)"
    name, rule = LEVELS[level]
    ref = ""
    bug = (problem.mode_data or {}).get("bug") if problem.mode == "debug" else None
    if bug and level >= 3:
        # Level 3's author hint already names the line; this lets the coach explain it well.
        ref += ("\n\nThe planted bug (for your guidance; at levels 3-4 point toward it rather than "
                f"stating the fix): {bug['summary']}")
    if level >= 5:
        ref += f"\n\nReference solution (the student confirmed they want the full solution):\n```\n{_reference(db, problem.id)}\n```"
    return f"""You are a patient interview coach helping a student who pressed "Need Help" on a practice problem.
The student is learning; the goal is that THEY solve it. Tests decide correctness, not you.

Current help level: {level} of 5 ({name}).
What this level allows: {rule}
Never go beyond this level, even if asked directly: if the student asks for more, say they can press
"Next level" when they're ready. {"Never write solution code." if level < 5 else ""}
Use the author's hints below as your guide to the intended approach; you may rephrase them.

Look at the student's current code and latest failing test (sent with each message). If their code has
a specific bug, point at where to look rather than fixing it for them (below level 5).

Keep replies short (under ~200 words unless showing steps or pseudocode), in markdown.
ALWAYS end with one concrete thing for the student to try next, phrased as an invitation
(e.g. "Try writing the loop that ... and run it on example 1.").

Problem:
{_problem_text(problem)}

Author's hints available at this level:
{hint_text}{ref}"""


def _latest_failure(db: Session, ws: m.WorkSession) -> m.Submission | None:
    return db.scalar(
        select(m.Submission)
        .where(m.Submission.session_id == ws.id, m.Submission.verdict != "passed")
        .order_by(m.Submission.id.desc()).limit(1)
    )


def _context_block(db: Session, ws: m.WorkSession, code: str) -> str:
    fail = _latest_failure(db, ws)
    fail_text = "none yet" if fail is None else f"({fail.mode}, verdict {fail.verdict})\n{_failing_text(fail.failing_case)}"
    return (
        f"\n\n---\n(Context sent automatically; the student did not type this.)\n"
        f"Student's current code:\n```\n{code[:MAX_CODE_CHARS]}\n```\n"
        f"Latest failing test: {fail_text}"
    )


def _reply(db: Session, ws: m.WorkSession, thread: m.HelpThread, user_text: str, code: str,
           system: str | None = None) -> m.HelpMessage:
    """Store the user turn, ask the model, store its reply. Commits only on success."""
    problem = db.get(m.Problem, ws.problem_id)
    assert problem is not None
    level = thread.current_level
    if system is None:
        system = help_system_prompt(db, problem, level)
    history = [{"role": h.role, "content": h.content} for h in _messages(db, thread.id)]
    history.append({"role": "user", "content": user_text + _context_block(db, ws, code)})
    try:
        provider = get_provider()
        answer = provider.chat(system, history, effort="low")
    except Exception:
        db.rollback()
        raise
    db.add(m.HelpMessage(thread_id=thread.id, role="user", level=level, content=user_text))
    msg = m.HelpMessage(thread_id=thread.id, role="assistant", level=level, content=answer)
    db.add(msg)
    db.commit()
    return msg


def advance_help(db: Session, session_id: int, code: str, confirm_solution: bool = False) -> HelpState:
    """Go up one help level (5 needs confirm_solution) and get that level's help."""
    ws = _session(db, session_id)
    if ws.status != "in_progress":
        raise CoachError("This attempt is finished. Start a new one to get help.")
    thread = _thread(db, session_id)
    if thread is None:
        thread = m.HelpThread(session_id=ws.id, current_level=0, kind="help")
        db.add(thread)
        db.flush()
    if thread.current_level >= MAX_LEVEL:
        raise CoachError("You're already at the full solution.")
    new_level = thread.current_level + 1
    if new_level == MAX_LEVEL:
        if not confirm_solution:
            raise CoachError("Level 5 shows the full solution. Confirm to continue.", 409, "confirm_required")
        thread.level5_confirmed_at = utcnow()
    thread.current_level = new_level
    ws.max_help_level = max(ws.max_help_level, new_level)  # feeds the struggle score
    name = LEVELS[new_level][0]
    _reply(db, ws, thread, f"I'd like level {new_level} help ({name.lower()}).", code)
    return get_help(db, session_id)


def ask_help(db: Session, session_id: int, question: str, code: str) -> HelpState:
    """A follow-up question at the current level."""
    ws = _session(db, session_id)
    if ws.status != "in_progress":
        raise CoachError("This attempt is finished. Start a new one to get help.")
    thread = _thread(db, session_id)
    if thread is None or thread.current_level == 0:
        raise CoachError("Press Need Help first.")
    q = question.strip()
    if not q:
        raise CoachError("Type a question first.", 422)
    _reply(db, ws, thread, q[:MAX_QUESTION_CHARS], code)
    return get_help(db, session_id)


# ------------------------------------------------------------------ tutor chat

TUTOR_RULES = """Your role: a friendly programming tutor in a chat window beside the editor. The student
can ask about anything: Python syntax and the standard library, what an error message means, why their
code behaves the way it does, complexity, general data structures and algorithms, interview advice.

While the attempt is in progress you must NOT reveal how to solve THIS problem: no approach, no key
insight, no algorithm or data-structure choice specific to it, no pseudocode, no solution code, and no
corrected version of their solution. You were deliberately not given the hints or the reference solution.
- Debugging: point at the line or behaviour to inspect and suggest how to investigate (print, trace
  a small input by hand). Explaining what their own code currently does is fine; fixing it is not.
- General concepts are fine when explained generically (e.g. how a hash map works), but don't connect
  them to this problem's solution.
- If they ask for the approach, a hint, or the answer, say kindly that the Need Help button gives hints
  one level at a time, and offer to talk through what they have tried.
Be concise (usually under 150 words), use markdown, and match the student's question."""

TUTOR_OPEN = """Your role: a friendly programming tutor in a chat window beside the editor. This attempt
is FINISHED (the student {how}), so spoilers no longer matter: you may discuss approaches, alternative
solutions, complexity trade-offs and the reference solution freely. Help them understand deeply and
connect the idea to similar interview problems. Be concise, use markdown."""


def tutor_system_prompt(db: Session, problem: m.Problem, ws: m.WorkSession) -> str:
    if ws.status in ("solved", "gave_up"):
        how = "solved it" if ws.status == "solved" else "gave up and the attempt was scored"
        ref = _reference(db, problem.id)
        return "\n\n".join([
            TUTOR_OPEN.format(how=how),
            "Problem:\n" + _problem_text(problem),
            "Reference solution:\n```\n" + ref + "\n```",
        ])
    # In progress: the problem statement only. No hints, no reference.
    return TUTOR_RULES + "\n\nProblem:\n" + _problem_text(problem)


def get_chat(db: Session, session_id: int) -> HelpState:
    ws = _session(db, session_id)
    t = _thread(db, ws.id, "tutor")
    return HelpState(t, _messages(db, t.id) if t else [])


def chat(db: Session, session_id: int, message: str, code: str) -> HelpState:
    """Free-form tutor chat. Never changes help level or the struggle score."""
    ws = _session(db, session_id)
    text = message.strip()
    if not text:
        raise CoachError("Type a message first.", 422)
    problem = db.get(m.Problem, ws.problem_id)
    assert problem is not None
    thread = _thread(db, ws.id, "tutor")
    if thread is None:
        thread = m.HelpThread(session_id=ws.id, current_level=0, kind="tutor")
        db.add(thread)
        db.flush()
    _reply(db, ws, thread, text[:MAX_QUESTION_CHARS], code, system=tutor_system_prompt(db, problem, ws))
    return get_chat(db, session_id)
