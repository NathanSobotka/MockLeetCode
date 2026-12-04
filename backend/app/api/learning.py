"""Sessions (time, give up, finish), settings, dashboard, progress, reviews."""
from __future__ import annotations

from dataclasses import asdict
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import models as m
from app.db.base import utcnow
from app.db.session import get_db
from app.learning import service as learning
from app.learning.config import get_config
from app.services import history, stats
from app.services.submissions import ProblemNotFound, get_active_problem, get_or_create_session

router = APIRouter(prefix="/api")

HEARTBEAT_MAX_SECONDS = 60


def _session_dict(ws: m.WorkSession, db: Session) -> dict:
    passed = db.scalar(
        select(m.Submission.id).where(
            m.Submission.session_id == ws.id, m.Submission.mode == "submit", m.Submission.verdict == "passed"
        ).limit(1)
    )
    return {
        "id": ws.id,
        "status": ws.status,
        "active_seconds": ws.active_seconds,
        "failed_submissions": ws.failed_submissions,
        "max_help_level": ws.max_help_level,
        "has_passing_submit": passed is not None,
        "started_at": ws.started_at.isoformat(),
        "timed": ws.timer_from_seconds is not None,
        "timer_from_seconds": ws.timer_from_seconds,
    }


def _session_or_404(db: Session, session_id: int) -> m.WorkSession:
    ws = db.get(m.WorkSession, session_id)
    if ws is None:
        raise HTTPException(404, "Session not found")
    return ws


class OpenSession(BaseModel):
    timed: bool = False  # only used when a new session is created


@router.post("/problems/{slug}/session")
def open_session(slug: str, body: OpenSession | None = None, db: Session = Depends(get_db)) -> dict:
    """The current in-progress session for this problem (created if needed)."""
    try:
        problem = get_active_problem(db, slug)
    except ProblemNotFound:
        raise HTTPException(404, f"Problem '{slug}' not found") from None
    ws = get_or_create_session(db, problem, timed=bool(body and body.timed))
    db.commit()
    return _session_dict(ws, db)


@router.post("/sessions/{session_id}/timer")
def start_timer(session_id: int, db: Session = Depends(get_db)) -> dict:
    """Switch the timer on mid-session. It counts from now, so earlier untimed thinking
    never becomes overtime. It can't be switched off again (that would erase the pressure
    you chose to practice under)."""
    ws = _session_or_404(db, session_id)
    if ws.status == "in_progress" and ws.timer_from_seconds is None:
        ws.timer_from_seconds = ws.active_seconds
        db.commit()
    return _session_dict(ws, db)


class Heartbeat(BaseModel):
    seconds: int = Field(ge=0, le=3600)


@router.post("/sessions/{session_id}/heartbeat")
def heartbeat(session_id: int, body: Heartbeat, db: Session = Depends(get_db)) -> dict:
    """Adds active time. The browser only sends these while the tab is visible."""
    ws = _session_or_404(db, session_id)
    if ws.status != "in_progress":
        return {"active_seconds": ws.active_seconds, "status": ws.status}
    ws.active_seconds += min(body.seconds, HEARTBEAT_MAX_SECONDS)
    ws.last_heartbeat_at = utcnow()
    db.commit()
    return {"active_seconds": ws.active_seconds, "status": ws.status}


class Finish(BaseModel):
    outcome: str = Field(pattern="^(solved|gave_up)$")
    confidence: int | None = Field(default=None, ge=0, le=2)


@router.post("/sessions/{session_id}/finish")
def finish(session_id: int, body: Finish, db: Session = Depends(get_db)) -> dict:
    _session_or_404(db, session_id)
    try:
        r = learning.finish_session(db, session_id, body.outcome, body.confidence)
    except learning.SessionError as e:
        raise HTTPException(409, str(e)) from None
    d = asdict(r)
    d["next_review_at"] = r.next_review_at.isoformat()
    return d


# ------------------------------------------------------------------ settings


class SettingsPatch(BaseModel):
    timezone: str | None = Field(default=None, max_length=64)
    daily_goal: int | None = Field(default=None, ge=1, le=50)


def _settings_dict(s: m.Settings) -> dict:
    return {"timezone": s.timezone, "daily_goal": s.daily_goal, "preferred_language": s.preferred_language}


@router.get("/settings")
def get_settings_(db: Session = Depends(get_db)) -> dict:
    s = learning.get_user_settings(db)
    db.commit()
    return _settings_dict(s)


@router.patch("/settings")
def patch_settings(body: SettingsPatch, db: Session = Depends(get_db)) -> dict:
    s = learning.get_user_settings(db)
    if body.timezone is not None:
        try:
            ZoneInfo(body.timezone)
        except (ZoneInfoNotFoundError, ValueError):
            raise HTTPException(422, f"Unknown timezone '{body.timezone}'") from None
        s.timezone = body.timezone
    if body.daily_goal is not None:
        s.daily_goal = body.daily_goal
    db.commit()
    return _settings_dict(s)


# ------------------------------------------------------------------ dashboard / progress


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db)) -> dict:
    data = stats.dashboard(db)
    db.commit()  # settings row may have been created
    return data


@router.get("/progress")
def progress(db: Session = Depends(get_db)) -> dict:
    return stats.progress(db)


@router.get("/reviews/due")
def reviews_due(db: Session = Depends(get_db)) -> list[dict]:
    return learning.due_reviews(db)


@router.get("/learning/config")
def learning_config() -> dict:
    """Read-only view of the weights, so the UI can explain scores."""
    return get_config().model_dump()


# ------------------------------------------------------------------ roadmap / history


@router.get("/roadmap")
def roadmap(track: str = Query("algorithms", pattern="^(algorithms|debugging|refactoring|patterns|databases)$"),
            db: Session = Depends(get_db)) -> dict:
    return history.roadmap(db, track)


@router.get("/history")
def history_list(
    kind: str | None = Query(default=None, pattern="^(problem|lld)$"),
    status: str | None = Query(default=None, pattern="^(in_progress|solved|gave_up|abandoned)$"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> dict:
    return history.history(db, kind=kind, status=status, limit=limit, offset=offset)


@router.get("/history/trends")
def history_trends(db: Session = Depends(get_db)) -> dict:
    return history.trends(db)


@router.get("/history/sessions/{session_id}")
def history_session(session_id: int, db: Session = Depends(get_db)) -> dict:
    d = history.problem_session_detail(db, session_id)
    if d is None:
        raise HTTPException(404, "Session not found")
    return d
