"""Walkthrough endpoints, mounted twice with the same shape:
    /api/sessions/{id}/walkthrough[...]      coding problems
    /api/lld/sessions/{id}/walkthrough[...]  LLD questions
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services import walkthrough as wt


class WalkIn(BaseModel):
    message: str = Field(default="", max_length=wt.MAX_MESSAGE)
    code: str | None = Field(default=None, max_length=wt.MAX_CODE)



def _router(kind: str, prefix: str) -> APIRouter:
    r = APIRouter(prefix=prefix)

    @r.get("/sessions/{session_id}/walkthrough")
    def get_state(session_id: int, db: Session = Depends(get_db)) -> dict:
        return wt.state(db, kind, session_id)

    async def _call(fn, db, session_id, *args):
        return await run_in_threadpool(fn, db, kind, session_id, *args)

    @r.post("/sessions/{session_id}/walkthrough/start")
    async def start(session_id: int, body: WalkIn, db: Session = Depends(get_db)) -> dict:
        return await _call(wt.start, db, session_id, body.code)

    @r.post("/sessions/{session_id}/walkthrough/reply")
    async def reply(session_id: int, body: WalkIn, db: Session = Depends(get_db)) -> dict:
        return await _call(wt.reply, db, session_id, body.message, body.code)

    @r.post("/sessions/{session_id}/walkthrough/stuck")
    async def stuck(session_id: int, body: WalkIn, db: Session = Depends(get_db)) -> dict:
        return await _call(wt.stuck, db, session_id, body.code)

    @r.post("/sessions/{session_id}/walkthrough/next")
    async def next_step(session_id: int, body: WalkIn, db: Session = Depends(get_db)) -> dict:
        return await _call(wt.next_step, db, session_id, body.code)

    return r


problem_router = _router("problem", "/api")
lld_router = _router("lld", "/api/lld")
