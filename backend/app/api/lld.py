"""LLD interview endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.llm.provider import LLMError
from app.services import lld
from app.services.coach import CoachError

router = APIRouter(prefix="/api/lld")


def _err(e: Exception) -> HTTPException:
    if isinstance(e, CoachError):
        return HTTPException(e.status, {"message": str(e), "code": e.code})
    if isinstance(e, LLMError):
        return HTTPException(e.status, {"message": str(e), "code": "llm"})
    raise e


@router.get("/questions")
def questions(db: Session = Depends(get_db)) -> list[dict]:
    return lld.list_questions(db)


@router.get("/questions/{slug}")
def question(slug: str, db: Session = Depends(get_db)) -> dict:
    try:
        return lld.public_question(lld.get_question(db, slug))
    except CoachError as e:
        raise _err(e) from None


@router.post("/questions/{slug}/session")
def open_session(slug: str, db: Session = Depends(get_db)) -> dict:
    try:
        return lld.session_dict(db, lld.open_session(db, slug))
    except CoachError as e:
        raise _err(e) from None


@router.get("/sessions/{session_id}")
def get_session(session_id: int, db: Session = Depends(get_db)) -> dict:
    try:
        return lld.session_dict(db, lld.get_session(db, session_id))
    except CoachError as e:
        raise _err(e) from None


class Heartbeat(BaseModel):
    seconds: int = Field(ge=0, le=3600)


@router.post("/sessions/{session_id}/heartbeat")
def heartbeat(session_id: int, body: Heartbeat, db: Session = Depends(get_db)) -> dict:
    try:
        ls = lld.heartbeat(db, session_id, body.seconds)
    except CoachError as e:
        raise _err(e) from None
    return {"active_seconds": ls.active_seconds, "status": ls.status}


class Message(BaseModel):
    text: str = Field(default="", max_length=lld.MAX_TEXT)
    code: str | None = Field(default=None, max_length=lld.MAX_CODE)
    diagram: str | None = Field(default=None, max_length=lld.MAX_DIAGRAM)


@router.post("/sessions/{session_id}/messages")
async def message(session_id: int, body: Message, db: Session = Depends(get_db)) -> dict:
    try:
        ls = await run_in_threadpool(lld.send_message, db, session_id, body.text, body.code, body.diagram)
    except (CoachError, LLMError) as e:
        raise _err(e) from None
    return lld.session_dict(db, ls)


@router.post("/sessions/{session_id}/advance")
def advance(session_id: int, db: Session = Depends(get_db)) -> dict:
    try:
        return lld.session_dict(db, lld.advance_stage(db, session_id))
    except CoachError as e:
        raise _err(e) from None


@router.get("/sessions/{session_id}/help")
def get_help(session_id: int, db: Session = Depends(get_db)) -> dict:
    try:
        return lld.help_dict(db, lld.get_session(db, session_id))
    except CoachError as e:
        raise _err(e) from None


class HelpNext(BaseModel):
    confirm_solution: bool = False


@router.post("/sessions/{session_id}/help/next")
async def help_next(session_id: int, body: HelpNext, db: Session = Depends(get_db)) -> dict:
    try:
        ls = await run_in_threadpool(lld.help_next, db, session_id, body.confirm_solution)
    except (CoachError, LLMError) as e:
        raise _err(e) from None
    return lld.help_dict(db, ls)


class HelpAsk(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


@router.post("/sessions/{session_id}/help/ask")
async def help_ask(session_id: int, body: HelpAsk, db: Session = Depends(get_db)) -> dict:
    try:
        ls = await run_in_threadpool(lld.help_ask, db, session_id, body.question)
    except (CoachError, LLMError) as e:
        raise _err(e) from None
    return lld.help_dict(db, ls)


class Finish(BaseModel):
    outcome: str = Field(pattern="^(solved|gave_up)$")
    confidence: int | None = Field(default=None, ge=0, le=2)


@router.post("/sessions/{session_id}/finish")
async def finish(session_id: int, body: Finish, db: Session = Depends(get_db)) -> dict:
    try:
        result = await run_in_threadpool(lld.finish, db, session_id, body.outcome, body.confidence)
    except (CoachError, LLMError) as e:
        raise _err(e) from None
    return {"finish": result, "session": lld.session_dict(db, lld.get_session(db, session_id))}
