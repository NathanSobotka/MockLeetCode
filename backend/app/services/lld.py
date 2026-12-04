"""LLD mock interviews: the AI interviewer, stage flow, Need Help, and grading.

What the model is given (and when):
  interviewer: question + current stage goal + that stage's hidden focus points;
               never the reference design or the hints.
  help:        hints up to the current level; the reference design only at a
               confirmed level 5.
  grader:      full transcript + rubric descriptors + reference design, once,
               when the student finishes.
"""
from __future__ import annotations

from dataclasses import asdict

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.content.lld import STAGES
from app.db import models as m
from app.db.base import utcnow
from app.learning import service as learning
from app.learning.config import get_config
from app.llm.provider import get_provider
from app.services.coach import CoachError

MAX_TEXT = 8000
MAX_CODE = 32 * 1024
MAX_DIAGRAM = 16 * 1024
HEARTBEAT_MAX_SECONDS = 60

HELP_LEVELS = {
    1: ("Questions", "Ask 2-3 questions that lead the student to notice what they are missing at this stage. "
                     "Do not name classes or patterns for them."),
    2: ("Nudge", "Point at one concrete gap (a missing responsibility, relationship or requirement) in a few sentences."),
    3: ("Steps", "Outline the main classes and how they collaborate as short steps, with a small scenario walkthrough. "
                 "No code."),
    4: ("Skeleton", "Give a class skeleton (names, key fields and method signatures) in pseudocode or a small "
                    "Mermaid classDiagram, and explain the reasoning briefly."),
    5: ("Reference", "Present the reference design, explain its key decisions, and compare it with the student's design."),
}


# ------------------------------------------------------------------ lookups


def get_question(db: Session, slug: str) -> m.LldQuestion:
    q = db.scalar(select(m.LldQuestion).where(m.LldQuestion.slug == slug))
    if q is None:
        raise CoachError(f"LLD question '{slug}' not found", 404, "not_found")
    return q


def get_session(db: Session, session_id: int) -> m.LldSession:
    ls = db.get(m.LldSession, session_id)
    if ls is None:
        raise CoachError("LLD session not found", 404, "not_found")
    return ls


def _stage_index(stage: str) -> int:
    return STAGES.index(stage) if stage in STAGES else len(STAGES)


def _messages(db: Session, ls: m.LldSession) -> list[m.LldMessage]:
    return list(db.scalars(select(m.LldMessage).where(m.LldMessage.lld_session_id == ls.id).order_by(m.LldMessage.id)))


def public_question(q: m.LldQuestion) -> dict:
    """What the student may see before finishing: no focus points, hints or reference."""
    return {
        "slug": q.slug,
        "title": q.title,
        "difficulty": q.difficulty,
        "target_minutes": (q.stages or {}).get("_target_minutes", get_config().lld.target_minutes),
        "prompt_md": q.prompt_md,
        "stages": [{"key": k, "goal": q.stages[k]["goal"]} for k in STAGES if k in q.stages],
        "rubric_categories": list(q.rubric),
    }


def list_questions(db: Session) -> list[dict]:
    """All questions with your history (attempts, last score, review due)."""
    tz = learning.user_tz(db)
    out = []
    for q in db.scalars(select(m.LldQuestion).order_by(m.LldQuestion.id)):
        finished = list(db.scalars(
            select(m.LldSession).where(m.LldSession.question_id == q.id, m.LldSession.status.in_(("solved", "gave_up")))
            .order_by(m.LldSession.ended_at.desc())
        ))
        open_id = db.scalar(select(m.LldSession.id).where(
            m.LldSession.question_id == q.id, m.LldSession.status == "in_progress").limit(1))
        item = db.scalar(select(m.ReviewItem).where(
            m.ReviewItem.item_type == "lld", m.ReviewItem.item_id == q.id, m.ReviewItem.reason == "scheduled"))
        out.append({
            "slug": q.slug,
            "title": q.title,
            "difficulty": q.difficulty,
            "attempts": len(finished),
            "last_struggle": finished[0].struggle_score if finished else None,
            "best_rubric_pct": max((s.rubric_pct for s in finished if s.rubric_pct is not None), default=None),
            "in_progress_session_id": open_id,
            "next_review_day": learning.local_day(item.due_at, tz).isoformat() if item else None,
            "mastered": bool(item and item.clean_streak >= get_config().schedule.problem_mastered_streak),
        })
    return out


# ------------------------------------------------------------------ session state


def session_dict(db: Session, ls: m.LldSession) -> dict:
    q = db.get(m.LldQuestion, ls.question_id)
    assert q is not None
    idx = _stage_index(ls.current_stage)
    finished = ls.status != "in_progress"
    thread = _help_thread(db, ls)
    show_reference = finished or bool(thread and thread.level5_confirmed_at)
    return {
        "id": ls.id,
        "status": ls.status,
        "current_stage": ls.current_stage,
        "stage_index": idx,
        "active_seconds": ls.active_seconds,
        "max_help_level": ls.max_help_level,
        "question": public_question(q),
        # The twist is revealed only once the interview reaches that stage.
        "new_requirement_md": q.new_requirement_md if idx >= STAGES.index("new_requirement") else None,
        "messages": [
            {"id": x.id, "stage": x.stage, "role": x.role, "text": x.text, "code": x.code,
             "diagram": x.diagram_mermaid, "created_at": x.created_at.isoformat()}
            for x in _messages(db, ls)
        ],
        "result": {
            "struggle": ls.struggle_score,
            "rubric_pct": ls.rubric_pct,
            "grading": ls.rubric_scores,
        } if finished else None,
        "reference_design_md": q.reference_design_md if show_reference else None,
    }


def open_session(db: Session, slug: str) -> m.LldSession:
    q = get_question(db, slug)
    ls = db.scalar(select(m.LldSession).where(m.LldSession.question_id == q.id, m.LldSession.status == "in_progress")
                   .order_by(m.LldSession.id.desc()).limit(1))
    if ls is None:
        ls = m.LldSession(question_id=q.id)
        db.add(ls)
        db.commit()
    return ls


def heartbeat(db: Session, session_id: int, seconds: int) -> m.LldSession:
    ls = get_session(db, session_id)
    if ls.status == "in_progress":
        ls.active_seconds += max(0, min(seconds, HEARTBEAT_MAX_SECONDS))
        db.commit()
    return ls


def _require_open(ls: m.LldSession) -> None:
    if ls.status != "in_progress":
        raise CoachError("This interview is finished. Start a new attempt to practise again.")


def advance_stage(db: Session, session_id: int) -> m.LldSession:
    ls = get_session(db, session_id)
    _require_open(ls)
    idx = _stage_index(ls.current_stage)
    if idx >= len(STAGES) - 1:
        raise CoachError("This is the last stage. Finish the interview to get your score.")
    ls.current_stage = STAGES[idx + 1]
    db.commit()
    return ls


# ------------------------------------------------------------------ interviewer


def interviewer_system_prompt(q: m.LldQuestion, stage: str) -> str:
    st = q.stages[stage]
    focus = "\n".join(f"- {f}" for f in st["interviewer_focus"])
    stage_list = " -> ".join(STAGES)
    twist = f"\n\nThe new requirement you introduced at this stage:\n{q.new_requirement_md}" if stage == "new_requirement" else ""
    return f"""You are a friendly but rigorous senior engineer running a low-level design (object-oriented design)
mock interview. The candidate is a student practising for interviews.

Interview stages: {stage_list}. Current stage: **{stage}**.
Stage goal (the candidate can see this): {st['goal']}
What you are probing for at this stage (private; do not read this list out):
{focus}

How to behave:
- Act like a real interviewer: respond to what the candidate actually said, acknowledge good points briefly,
  and ask 1-2 probing follow-up questions at a time. Keep replies under ~150 words.
- Do NOT design the system for them. Never present a full class list, a full diagram or code of your own.
  If they ask for the answer, say this is their design to drive and suggest the Need Help button.
- When they clarify requirements, answer as the interviewer would, with sensible concrete answers, and
  encourage them to write down assumptions.
- They may attach code or a Mermaid classDiagram; read it carefully and ask about specific parts.
- If the current stage looks well covered, say so and suggest moving to the next stage.
- Stay on the current stage; earlier stages can be referenced.

The question:
{q.prompt_md}{twist}"""


def _student_content(msg: m.LldMessage) -> str:
    parts = [f"[stage: {msg.stage}]", msg.text or ""]
    if msg.code:
        parts.append(f"Attached code:\n```\n{msg.code}\n```")
    if msg.diagram_mermaid:
        parts.append(f"Attached class diagram:\n```mermaid\n{msg.diagram_mermaid}\n```")
    return "\n\n".join(p for p in parts if p)


def send_message(db: Session, session_id: int, text: str, code: str | None, diagram: str | None) -> m.LldSession:
    """Student turn + interviewer reply. Nothing is stored if the AI call fails."""
    ls = get_session(db, session_id)
    _require_open(ls)
    text = (text or "").strip()
    code = (code or "").strip() or None
    diagram = (diagram or "").strip() or None
    if not (text or code or diagram):
        raise CoachError("Write an answer, or attach code or a diagram.", 422)
    q = db.get(m.LldQuestion, ls.question_id)
    assert q is not None
    msg = m.LldMessage(lld_session_id=ls.id, stage=ls.current_stage, role="user",
                       text=text[:MAX_TEXT], code=code[:MAX_CODE] if code else None,
                       diagram_mermaid=diagram[:MAX_DIAGRAM] if diagram else None)
    history = []
    for h in _messages(db, ls) + [msg]:
        # The DB says "interviewer"; the Messages API only knows "user" / "assistant".
        api_role = "user" if h.role == "user" else "assistant"
        history.append({"role": api_role, "content": _student_content(h) if h.role == "user" else h.text})
    try:
        reply = get_provider().chat(interviewer_system_prompt(q, ls.current_stage), history, effort="low")
    except Exception:
        db.rollback()
        raise
    db.add(msg)
    db.add(m.LldMessage(lld_session_id=ls.id, stage=ls.current_stage, role="interviewer", text=reply))
    db.commit()
    return ls


# ------------------------------------------------------------------ need help


def _help_thread(db: Session, ls: m.LldSession) -> m.HelpThread | None:
    return db.scalar(select(m.HelpThread).where(m.HelpThread.lld_session_id == ls.id, m.HelpThread.kind == "help"))


def help_dict(db: Session, ls: m.LldSession) -> dict:
    t = _help_thread(db, ls)
    msgs = list(db.scalars(select(m.HelpMessage).where(m.HelpMessage.thread_id == t.id).order_by(m.HelpMessage.id))) if t else []
    return {
        "level": t.current_level if t else 0,
        "max_level": 5,
        "level_names": {k: v[0] for k, v in HELP_LEVELS.items()},
        "solution_confirmed": bool(t and t.level5_confirmed_at),
        "messages": [{"id": x.id, "role": x.role, "level": x.level, "content": x.content,
                      "created_at": x.created_at.isoformat()} for x in msgs],
    }


def help_system_prompt(q: m.LldQuestion, level: int, stage: str) -> str:
    hints = q.hints or {}
    hint_text = "\n".join(f"[hint level {k}] {hints[str(k)]}" for k in range(1, min(level, 4) + 1) if str(k) in hints)
    name, rule = HELP_LEVELS[level]
    ref = f"\n\nReference design (the student confirmed they want it):\n{q.reference_design_md}" if level >= 5 else ""
    return f"""You are a coach helping a student who pressed "Need Help" during a low-level design mock interview.
The goal is that THEY produce the design. Current interview stage: {stage}.

Help level {level} of 5 ({name}). What this level allows: {rule}
Never go beyond this level, even if asked; they can press "Next level" for more.
Use the author's hints below as your guide; you may rephrase them. Keep replies short, in markdown, and
always end with one concrete thing for the student to try next in the interview.

The question:
{q.prompt_md}

Author's hints available at this level:
{hint_text or '(none)'}{ref}"""


def _transcript_tail(db: Session, ls: m.LldSession, n: int = 6) -> str:
    msgs = _messages(db, ls)[-n:]
    if not msgs:
        return "(the student has not answered yet)"
    return "\n\n".join(f"{'Student' if x.role == 'user' else 'Interviewer'}: {_student_content(x) if x.role == 'user' else x.text}"
                       for x in msgs)


def _help_reply(db: Session, ls: m.LldSession, thread: m.HelpThread, user_text: str) -> None:
    q = db.get(m.LldQuestion, ls.question_id)
    assert q is not None
    prior = list(db.scalars(select(m.HelpMessage).where(m.HelpMessage.thread_id == thread.id).order_by(m.HelpMessage.id)))
    history = [{"role": h.role, "content": h.content} for h in prior]
    context = f"\n\n---\n(Context sent automatically.)\nRecent interview transcript:\n{_transcript_tail(db, ls)}"
    history.append({"role": "user", "content": user_text + context})
    try:
        answer = get_provider().chat(help_system_prompt(q, thread.current_level, ls.current_stage), history, effort="low")
    except Exception:
        db.rollback()
        raise
    db.add(m.HelpMessage(thread_id=thread.id, role="user", level=thread.current_level, content=user_text))
    db.add(m.HelpMessage(thread_id=thread.id, role="assistant", level=thread.current_level, content=answer))
    db.commit()


def help_next(db: Session, session_id: int, confirm_solution: bool = False) -> m.LldSession:
    ls = get_session(db, session_id)
    _require_open(ls)
    thread = _help_thread(db, ls)
    if thread is None:
        thread = m.HelpThread(lld_session_id=ls.id, current_level=0, kind="help")
        db.add(thread)
        db.flush()
    if thread.current_level >= 5:
        raise CoachError("You're already at the reference design.")
    new_level = thread.current_level + 1
    if new_level == 5:
        if not confirm_solution:
            raise CoachError("Level 5 shows the reference design. Confirm to continue.", 409, "confirm_required")
        thread.level5_confirmed_at = utcnow()
    thread.current_level = new_level
    ls.max_help_level = max(ls.max_help_level, new_level)
    _help_reply(db, ls, thread, f"I'd like level {new_level} help ({HELP_LEVELS[new_level][0].lower()}).")
    return ls


def help_ask(db: Session, session_id: int, question: str) -> m.LldSession:
    ls = get_session(db, session_id)
    _require_open(ls)
    thread = _help_thread(db, ls)
    if thread is None or thread.current_level == 0:
        raise CoachError("Press Need Help first.")
    q = question.strip()
    if not q:
        raise CoachError("Type a question first.", 422)
    _help_reply(db, ls, thread, q[:2000])
    return ls


# ------------------------------------------------------------------ grading + finish


def grading_schema(categories: list[str]) -> dict:
    cat = {
        "type": "object",
        "properties": {"score": {"type": "integer", "enum": [0, 1, 2, 3, 4]}, "reason": {"type": "string"}},
        "required": ["score", "reason"],
        "additionalProperties": False,
    }
    return {
        "type": "object",
        "properties": {
            "scores": {"type": "object", "properties": {c: cat for c in categories},
                       "required": categories, "additionalProperties": False},
            "summary": {"type": "string"},
            "strengths": {"type": "array", "items": {"type": "string"}},
            "improvements": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["scores", "summary", "strengths", "improvements"],
        "additionalProperties": False,
    }


GRADER_SYSTEM = """You grade a low-level design mock interview fairly and specifically.
Score each rubric category 0-4 using ONLY evidence from the candidate's own messages (not the interviewer's):
  4 = matches the "strong" description; 3 = mostly strong, minor gaps; 2 = partial;
  1 = close to the "weak" description; 0 = not addressed at all.
Stages the candidate never reached or skipped earn low scores for what they would have covered.
Each reason: 1-2 sentences quoting or pointing at what the candidate did or missed.
The reference design is for calibration only: different but sound designs deserve full credit.
summary: 2-3 sentences. strengths: 1-4 items. improvements: 1-5 concrete, actionable items."""


def _grade(db: Session, ls: m.LldSession, q: m.LldQuestion) -> dict:
    msgs = _messages(db, ls)
    if not any(x.role == "user" for x in msgs):
        raise CoachError("Answer at least one stage before finishing (or give up).", 409, "empty")
    cats = get_config().lld.rubric_categories
    rubric = "\n".join(f"- {c}: strong = {q.rubric[c]['strong']} | weak = {q.rubric[c]['weak']}" for c in cats)
    transcript = "\n\n".join(
        f"[{x.stage}] {'CANDIDATE' if x.role == 'user' else 'INTERVIEWER'}: "
        + (_student_content(x) if x.role == "user" else x.text)
        for x in msgs
    )
    user = (f"Question:\n{q.prompt_md}\n\nNew requirement (final stage):\n{q.new_requirement_md}\n\n"
            f"Rubric:\n{rubric}\n\nReference design (calibration only):\n{q.reference_design_md}\n\n"
            f"Stage reached: {ls.current_stage}\n\nTranscript:\n{transcript}")
    return get_provider().json(GRADER_SYSTEM, [{"role": "user", "content": user}], grading_schema(cats), effort="medium")


def finish(db: Session, session_id: int, outcome: str, confidence: int | None = None) -> dict:
    """Grade (if completed), then score and schedule via the learning service."""
    ls = get_session(db, session_id)
    _require_open(ls)
    q = db.get(m.LldQuestion, ls.question_id)
    assert q is not None
    grading = None
    numbers = None
    if outcome == "solved":
        grading = _grade(db, ls, q)  # an AI failure here leaves the session untouched
        numbers = {c: v.get("score", 0) for c, v in grading.get("scores", {}).items()}
    try:
        r = learning.finish_lld_session(db, ls.id, outcome, rubric_scores=numbers, confidence=confidence)
    except learning.SessionError as e:
        raise CoachError(str(e)) from None
    if grading is not None:
        ls.rubric_scores = grading  # keep the reasons, not just the numbers
        db.commit()
    d = asdict(r)
    d["next_review_at"] = r.next_review_at.isoformat()
    return d


def history_counts(db: Session) -> dict:
    return {"lld_sessions": db.scalar(select(func.count()).select_from(m.LldSession)) or 0}
