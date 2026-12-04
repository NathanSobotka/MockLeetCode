"""AI endpoints: code review and Need Help. LLM errors become friendly HTTP errors."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import models as m
from app.db.session import get_db
from app.learning.service import get_user_settings
from app.llm import provider as llm
from app.llm.provider import LLMError, llm_status
from app.services import coach

router = APIRouter(prefix="/api")

MAX_CODE = 64 * 1024


def _err(e: Exception) -> HTTPException:
    if isinstance(e, coach.CoachError):
        return HTTPException(e.status, {"message": str(e), "code": e.code})
    if isinstance(e, LLMError):
        return HTTPException(e.status, {"message": str(e), "code": "llm"})
    raise e


def _review_dict(r: m.CodeReview, db: Session | None = None) -> dict:
    d = {"submission_id": r.submission_id, "model": r.model, "created_at": r.created_at.isoformat(), **r.review}
    if db is not None and r.review.get("kind") == "rubric":
        # Debug/refactor/pattern: the rubric completed the submission's score; send it along.
        sub = db.get(m.Submission, r.submission_id)
        d["quality"] = sub.quality if sub else None
    return d


def _help_dict(state: coach.HelpState) -> dict:
    t = state.thread
    return {
        "level": t.current_level if t else 0,
        "max_level": state.max_level,
        "level_names": {k: v[0] for k, v in coach.LEVELS.items()},
        "solution_confirmed": bool(t and t.level5_confirmed_at),
        "messages": [
            {"id": x.id, "role": x.role, "level": x.level, "content": x.content, "created_at": x.created_at.isoformat()}
            for x in state.messages
        ],
    }


@router.get("/llm/status")
def status() -> dict:
    return llm_status()


# ---- Settings page: choose the AI (Phase 8). Keys never pass through these routes.

class LlmChoice(BaseModel):
    provider: str | None = Field(default=None, max_length=32)  # None = back to .env
    model: str | None = Field(default=None, max_length=128)


@router.put("/llm/choice")
def put_choice(body: LlmChoice, db: Session = Depends(get_db)) -> dict:
    if body.provider is not None and body.provider not in llm.PROVIDERS:
        raise HTTPException(422, {"message": f"Unknown provider '{body.provider}'", "code": "llm"})
    s = get_user_settings(db)
    s.llm_provider = body.provider
    s.llm_model = (body.model or "").strip() or None
    db.commit()
    llm.set_choice(s.llm_provider, s.llm_model)
    return llm_status()


@router.get("/llm/models")
async def models(provider: str) -> dict:
    """Model names the provider offers to this key (for the Settings page's model picker)."""
    if provider not in llm.PROVIDERS:
        raise HTTPException(422, {"message": f"Unknown provider '{provider}'", "code": "llm"})

    def fetch() -> list[str]:
        # list_models needs a client but no model: build with a placeholder model name.
        p = llm.build_provider(provider, "list-models")
        return p.list_models()  # type: ignore[attr-defined]

    try:
        return {"provider": provider, "models": await run_in_threadpool(fetch)}
    except LLMError as e:
        raise _err(e) from None


class LlmTest(BaseModel):
    provider: str = Field(max_length=32)
    model: str = Field(min_length=1, max_length=128)


@router.post("/llm/test")
async def test_choice(body: LlmTest) -> dict:
    """One tiny real request, so a typo in a key or model shows up before you need help."""
    if body.provider not in llm.PROVIDERS:
        raise HTTPException(422, {"message": f"Unknown provider '{body.provider}'", "code": "llm"})

    def ping() -> str:
        return llm.build_provider(body.provider, body.model).chat(
            "You are a connection test. Reply with exactly: OK", [{"role": "user", "content": "Test"}])

    try:
        reply = await run_in_threadpool(ping)
    except LLMError as e:
        raise _err(e) from None
    return {"ok": True, "reply": reply[:200]}


@router.post("/submissions/{submission_id}/review")
async def review(submission_id: int, force: bool = False, db: Session = Depends(get_db)) -> dict:
    # The LLM call blocks for several seconds: run it off the event loop.
    try:
        r = await run_in_threadpool(coach.review_submission, db, submission_id, force)
    except (coach.CoachError, LLMError) as e:
        raise _err(e) from None
    return _review_dict(r, db)


@router.get("/sessions/{session_id}/help")
def get_help(session_id: int, db: Session = Depends(get_db)) -> dict:
    try:
        return _help_dict(coach.get_help(db, session_id))
    except coach.CoachError as e:
        raise _err(e) from None


class Advance(BaseModel):
    code: str = Field(default="", max_length=MAX_CODE)
    confirm_solution: bool = False


@router.post("/sessions/{session_id}/help/next")
async def next_level(session_id: int, body: Advance, db: Session = Depends(get_db)) -> dict:
    try:
        state = await run_in_threadpool(coach.advance_help, db, session_id, body.code, body.confirm_solution)
    except (coach.CoachError, LLMError) as e:
        raise _err(e) from None
    return _help_dict(state)


class Ask(BaseModel):
    question: str = Field(min_length=1, max_length=coach.MAX_QUESTION_CHARS)
    code: str = Field(default="", max_length=MAX_CODE)


@router.post("/sessions/{session_id}/help/ask")
async def ask(session_id: int, body: Ask, db: Session = Depends(get_db)) -> dict:
    try:
        state = await run_in_threadpool(coach.ask_help, db, session_id, body.question, body.code)
    except (coach.CoachError, LLMError) as e:
        raise _err(e) from None
    return _help_dict(state)


@router.get("/sessions/{session_id}/chat")
def get_chat(session_id: int, db: Session = Depends(get_db)) -> dict:
    try:
        st = coach.get_chat(db, session_id)
    except coach.CoachError as e:
        raise _err(e) from None
    return _chat_dict(db, session_id, st)


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=coach.MAX_QUESTION_CHARS)
    code: str = Field(default="", max_length=MAX_CODE)


@router.post("/sessions/{session_id}/chat")
async def post_chat(session_id: int, body: ChatIn, db: Session = Depends(get_db)) -> dict:
    try:
        st = await run_in_threadpool(coach.chat, db, session_id, body.message, body.code)
    except (coach.CoachError, LLMError) as e:
        raise _err(e) from None
    return _chat_dict(db, session_id, st)


def _chat_dict(db: Session, session_id: int, st: coach.HelpState) -> dict:
    ws = db.get(m.WorkSession, session_id)
    return {
        "open_mode": bool(ws and ws.status in ("solved", "gave_up")),
        "messages": [
            {"id": x.id, "role": x.role, "content": x.content, "created_at": x.created_at.isoformat()}
            for x in st.messages
        ],
    }
