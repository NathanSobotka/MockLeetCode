"""Help threads: the AI conversations attached to a problem or LLD session.

Three features store their chats in help_threads/help_messages: Need Help ("help"), the
open tutor chat ("tutor") and the give-up walkthrough ("walk"). They differ only in which
session column the thread hangs off, so the lookups and the JSON shape live here once.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import models as m


def find(db: Session, owner: str, session_id: int, kind: str = "help") -> m.HelpThread | None:
    """The `kind` thread of a problem session (owner "problem") or an LLD session (owner "lld")."""
    col = m.HelpThread.session_id if owner == "problem" else m.HelpThread.lld_session_id
    return db.scalar(select(m.HelpThread).where(col == session_id, m.HelpThread.kind == kind))


def messages(db: Session, thread: m.HelpThread | None) -> list[m.HelpMessage]:
    if thread is None:
        return []
    return list(db.scalars(select(m.HelpMessage).where(m.HelpMessage.thread_id == thread.id).order_by(m.HelpMessage.id)))


def message_dict(x: m.HelpMessage, level_key: str = "level") -> dict:
    """The walkthrough calls a message's level its "step"."""
    return {"id": x.id, "role": x.role, level_key: x.level, "content": x.content,
            "created_at": x.created_at.isoformat()}


def help_dict(thread: m.HelpThread | None, msgs: list[m.HelpMessage], level_names: dict, max_level: int = 5) -> dict:
    """The Need Help panel's state; the same shape for problems and LLD."""
    return {
        "level": thread.current_level if thread else 0,
        "max_level": max_level,
        "level_names": {k: v[0] for k, v in level_names.items()},
        "solution_confirmed": bool(thread and thread.level5_confirmed_at),
        "messages": [message_dict(x) for x in msgs],
    }
