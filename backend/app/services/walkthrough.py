"""Structured walkthroughs: "I don't know how to do this, teach me step by step".

Offered only after Give Up, so the attempt is already scored (struggle 100,
review tomorrow, clean streak reset). A walkthrough never changes scores:
mastery still needs later independent clean solves.

One engine serves coding problems and LLD questions; only the step list and
the material handed to the model differ. The model gets everything (reference
included) because the attempt is over, but it is told to teach ONE step at a
time and make the student do each step, never handing over a later step's
answer or the finished solution.

State lives in a HelpThread with kind="walk": current_level is the 1-based
step, and total+1 means finished. Messages are HelpMessages tagged with
their step in `level`.
"""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import models as m
from app.llm.provider import get_provider
from app.services import coach
from app.services.coach import CoachError

MAX_MESSAGE = 4000
MAX_CODE = 64 * 1024
DONE_MARKER = "Step complete"

# (key, title, what the student must produce in this step)
PROBLEM_STEPS = [
    ("understand", "Understand the problem",
     "Restate the task in their own words: inputs, output, constraints, and anything unclear."),
    ("by_hand", "Solve an example by hand",
     "Work one small example by hand, step by step, and notice what they did mentally."),
    ("brute_force", "Brute force",
     "Describe the simplest correct approach and its time and space complexity."),
    ("pattern", "Find the bottleneck and the pattern",
     "Identify what work the brute force repeats, and which idea or data structure removes it."),
    ("optimise", "Design the efficient algorithm",
     "Describe the efficient algorithm step by step (plain words or pseudocode) and its complexity."),
    ("code", "Write the code",
     "Write the solution in the editor, piece by piece; the coach reviews what they wrote."),
    ("test", "Test and edge cases",
     "List edge cases, dry-run the code on one of them, and fix anything that breaks."),
]

LLD_STEPS = [
    ("clarify", "Clarify requirements",
     "List the questions to ask and write down the assumptions/scope."),
    ("classes", "Find the classes",
     "Name the core classes and give each one a single clear responsibility."),
    ("relationships", "Relationships and key methods",
     "Connect the classes (has-a / is-a / uses) and walk one main scenario through the methods."),
    ("patterns", "Principles and patterns",
     "Spot what is likely to change and isolate it (strategy, state, observer...), and apply SOLID."),
    ("new_requirement", "Handle the new requirement",
     "Extend the design for the twist with as few edits to existing classes as possible."),
    ("recap", "Recap and edge cases",
     "List the edge cases the design must handle and summarise the final design in a few lines."),
]

WALK_SYSTEM = """You are a patient coach running a STRUCTURED WALKTHROUGH for a student who gave up on
{what} and wants to learn how to approach it. The attempt is already scored; your only job is teaching.

The walkthrough has these steps (the student sees this list):
{plan}

We are on step {n} of {total}: **{title}**. In this step the student must: {task}

Rules:
- Teach ONLY the current step. Do not reveal the conclusions of later steps (for example, do not name the
  optimal technique before the "pattern" step, and never give the full solution{code_rule}).
- When a step starts: explain in at most ~120 words what this step is and why it matters (a tiny general
  example is fine), then ask the student to do it. One clear instruction.
- When the student answers: say specifically what is right, correct what is wrong, and ask a follow-up if
  something important is missing. Be encouraging but honest.
- If the student says they are stuck: explain more concretely, work through a small worked example of THIS
  step with them, then ask a smaller, easier question. Never just do the step for them.
- When the student's answer covers the step well enough, give a 1-2 sentence summary of what they now know
  and end your message with exactly: "✅ {done}, press **Next step**."
- Use markdown. Keep each reply under ~200 words.

{material}"""


@dataclass
class _Owner:
    kind: str  # problem | lld
    session_id: int
    status: str
    steps: list[tuple[str, str, str]]


def _owner(db: Session, kind: str, session_id: int) -> tuple[_Owner, object]:
    if kind == "problem":
        s = coach._session(db, session_id)
        return _Owner(kind, s.id, s.status, PROBLEM_STEPS), s
    s = db.get(m.LldSession, session_id)
    if s is None:
        raise CoachError("LLD session not found", 404, "not_found")
    return _Owner(kind, s.id, s.status, LLD_STEPS), s


def _thread(db: Session, o: _Owner) -> m.HelpThread | None:
    col = m.HelpThread.session_id if o.kind == "problem" else m.HelpThread.lld_session_id
    return db.scalar(select(m.HelpThread).where(col == o.session_id, m.HelpThread.kind == "walk"))


def _msgs(db: Session, t: m.HelpThread) -> list[m.HelpMessage]:
    return list(db.scalars(select(m.HelpMessage).where(m.HelpMessage.thread_id == t.id).order_by(m.HelpMessage.id)))


def state(db: Session, kind: str, session_id: int) -> dict:
    o, _ = _owner(db, kind, session_id)
    t = _thread(db, o)
    msgs = _msgs(db, t) if t else []
    step = t.current_level if t else 0
    last = next((x for x in reversed(msgs) if x.role == "assistant"), None)
    return {
        "available": o.status == "gave_up",
        "started": t is not None,
        "step": step,
        "total": len(o.steps),
        "finished": bool(t and step > len(o.steps)),
        # The coach marks a step as covered; the UI then highlights "Next step".
        "step_done": bool(last and last.level == step and DONE_MARKER in last.content),
        "steps": [{"key": k, "title": title} for k, title, _ in o.steps],
        "messages": [{"id": x.id, "role": x.role, "step": x.level, "content": x.content,
                      "created_at": x.created_at.isoformat()} for x in msgs],
    }


# ------------------------------------------------------------------ prompt material


def _problem_material(db: Session, ws: m.WorkSession) -> tuple[str, str]:
    p = db.get(m.Problem, ws.problem_id)
    assert p is not None
    hints = db.scalars(select(m.Hint).where(m.Hint.problem_id == p.id).order_by(m.Hint.level))
    hint_text = "\n".join(f"[{h.level}] {h.content_md}" for h in hints)
    material = (f"Problem:\n{coach._problem_text(p)}\n\n"
                f"Expected complexity: time {p.expected_time or '?'}, space {p.expected_space or '?'}\n\n"
                f"Author's hints (in increasing detail; use them to pace the steps):\n{hint_text or '(none)'}\n\n"
                f"Reference solution (for YOUR understanding; never paste it):\n```python\n"
                f"{coach._reference(db, p.id)}\n```")
    return f'the coding problem "{p.title}"', material


def _lld_material(db: Session, ls: m.LldSession) -> tuple[str, str]:
    q = db.get(m.LldQuestion, ls.question_id)
    assert q is not None
    hints = "\n".join(f"[{k}] {v}" for k, v in sorted((q.hints or {}).items()))
    rubric = "\n".join(f"- {c}: strong = {v['strong']}" for c, v in (q.rubric or {}).items())
    material = (f"LLD question:\n{q.prompt_md}\n\nThe new requirement (only discuss it from the "
                f"'new_requirement' step on):\n{q.new_requirement_md}\n\nWhat a strong answer covers:\n{rubric}\n\n"
                f"Author's hints:\n{hints}\n\nReference design (for YOUR understanding; build it up with the "
                f"student, never paste it whole):\n{q.reference_design_md}")
    return f'the low-level design question "{q.title}"', material


def system_prompt(db: Session, o: _Owner, owner_obj, step: int) -> str:
    what, material = (_problem_material(db, owner_obj) if o.kind == "problem" else _lld_material(db, owner_obj))
    _, title, task = o.steps[step - 1]
    plan = "\n".join(f"{i}. {t}" for i, (_, t, _) in enumerate(o.steps, 1))
    code_rule = " code; in the code step, have them write it and review their pieces" if o.kind == "problem" else ""
    return WALK_SYSTEM.format(what=what, plan=plan, n=step, total=len(o.steps), title=title, task=task,
                              code_rule=code_rule, done=DONE_MARKER, material=material)


# ------------------------------------------------------------------ actions


def _turn(db: Session, o: _Owner, owner_obj, t: m.HelpThread, user_text: str, code: str | None) -> None:
    """Store the student turn and the coach reply together; nothing is stored if the AI call fails."""
    history = [{"role": x.role, "content": x.content} for x in _msgs(db, t)][-40:]
    content = user_text
    code = (code or "").strip()
    if code:
        label = "Student's current code" if o.kind == "problem" else "Student's attached code/diagram"
        content += f"\n\n---\n{label}:\n```\n{code[:MAX_CODE]}\n```"
    history.append({"role": "user", "content": content})
    if history[0]["role"] != "user":  # the API needs a user turn first
        history.insert(0, {"role": "user", "content": "(walkthrough continues)"})
    try:
        answer = get_provider().chat(system_prompt(db, o, owner_obj, t.current_level), history, effort="low")
    except Exception:
        db.rollback()
        raise
    db.add(m.HelpMessage(thread_id=t.id, role="user", level=t.current_level, content=user_text))
    db.add(m.HelpMessage(thread_id=t.id, role="assistant", level=t.current_level, content=answer))
    db.commit()


def _require_gave_up(o: _Owner) -> None:
    if o.status != "gave_up":
        raise CoachError("The walkthrough opens after you give up on this attempt.", 409, "not_gave_up")


def start(db: Session, kind: str, session_id: int, code: str | None = None) -> dict:
    o, obj = _owner(db, kind, session_id)
    _require_gave_up(o)
    t = _thread(db, o)
    if t is None:
        t = m.HelpThread(kind="walk", current_level=1,
                         session_id=session_id if kind == "problem" else None,
                         lld_session_id=session_id if kind == "lld" else None)
        db.add(t)
        db.flush()
        _turn(db, o, obj, t, "Please start the walkthrough with step 1.", code)
    return state(db, kind, session_id)


def _active(db: Session, kind: str, session_id: int) -> tuple[_Owner, object, m.HelpThread]:
    o, obj = _owner(db, kind, session_id)
    _require_gave_up(o)
    t = _thread(db, o)
    if t is None:
        raise CoachError("Start the walkthrough first.", 409, "not_started")
    if t.current_level > len(o.steps):
        raise CoachError("The walkthrough is finished.", 409, "finished")
    return o, obj, t


def reply(db: Session, kind: str, session_id: int, message: str, code: str | None = None) -> dict:
    text = (message or "").strip()
    if not text:
        raise CoachError("Write your answer first.", 422)
    o, obj, t = _active(db, kind, session_id)
    _turn(db, o, obj, t, text[:MAX_MESSAGE], code)
    return state(db, kind, session_id)


def stuck(db: Session, kind: str, session_id: int, code: str | None = None) -> dict:
    o, obj, t = _active(db, kind, session_id)
    _turn(db, o, obj, t, "I'm stuck on this step. Please explain it more concretely with a small example "
                         "and give me an easier question.", code)
    return state(db, kind, session_id)


def next_step(db: Session, kind: str, session_id: int, code: str | None = None) -> dict:
    """Move on (the student may move on even if the coach hasn't marked the step done)."""
    o, obj, t = _active(db, kind, session_id)
    t.current_level += 1
    if t.current_level > len(o.steps):
        db.commit()  # finished: no AI call needed
        return state(db, kind, session_id)
    _, title, _ = o.steps[t.current_level - 1]
    _turn(db, o, obj, t, f"I'm ready for step {t.current_level}: {title}.", code)
    return state(db, kind, session_id)
