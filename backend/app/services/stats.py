"""Dashboard and Progress page numbers.

Activity is bucketed by the user's local calendar day in Python (not SQL), so
the queries stay portable between SQLite and PostgreSQL.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import models as m
from app.db.base import utcnow
from app.learning import service as learning
from app.learning.schedule import local_day, start_of_local_day

DIFFS = ("easy", "medium", "hard")
TRACKED_LISTS = {"blind75": "Blind 75", "neetcode150": "NeetCode 150"}


def _solved_counts(db: Session) -> dict:
    totals = dict(db.execute(
        select(m.Problem.difficulty, func.count()).where(m.Problem.is_active.is_(True)).group_by(m.Problem.difficulty)
    ).all())
    solved = dict(db.execute(
        select(m.Problem.difficulty, func.count())
        .join(m.ProblemProgress, m.ProblemProgress.problem_id == m.Problem.id)
        .where(m.Problem.is_active.is_(True), m.ProblemProgress.status.in_(("solved", "mastered")))
        .group_by(m.Problem.difficulty)
    ).all())
    attempted = db.scalar(
        select(func.count()).select_from(m.ProblemProgress)
        .join(m.Problem, m.Problem.id == m.ProblemProgress.problem_id)
        .where(m.Problem.is_active.is_(True), m.ProblemProgress.status == "attempted")
    ) or 0
    mastered = db.scalar(
        select(func.count()).select_from(m.ProblemProgress)
        .join(m.Problem, m.Problem.id == m.ProblemProgress.problem_id)
        .where(m.Problem.is_active.is_(True), m.ProblemProgress.status == "mastered")
    ) or 0
    by_diff = {d: {"solved": solved.get(d, 0), "total": totals.get(d, 0)} for d in DIFFS}
    return {
        "solved": sum(solved.values()),
        "total": sum(totals.values()),
        "attempted": attempted,
        "mastered": mastered,
        "by_difficulty": by_diff,
    }


def _activity_days(db: Session, tz, since: datetime) -> tuple[Counter, Counter, Counter]:
    """(submissions per day, distinct problems solved per day, active seconds per day)."""
    subs = Counter()
    for (created,) in db.execute(select(m.Submission.created_at).where(m.Submission.created_at >= since)):
        subs[local_day(created, tz)] += 1
    solved_sets: dict[date, set[int]] = defaultdict(set)
    seconds = Counter()
    for pid, ended, status, secs in db.execute(
        select(m.WorkSession.problem_id, m.WorkSession.ended_at, m.WorkSession.status, m.WorkSession.active_seconds)
        .where(m.WorkSession.ended_at.is_not(None), m.WorkSession.ended_at >= since)
    ):
        day = local_day(ended, tz)
        if status == "solved":
            solved_sets[day].add(pid)
        seconds[day] += secs or 0
    # Time spent in sessions that are still open counts on the day they started.
    for started, secs in db.execute(
        select(m.WorkSession.started_at, m.WorkSession.active_seconds)
        .where(m.WorkSession.status == "in_progress", m.WorkSession.started_at >= since)
    ):
        seconds[local_day(started, tz)] += secs or 0
    solved = Counter({d: len(s) for d, s in solved_sets.items()})
    return subs, solved, seconds


def _streaks(active_days: set[date], today: date) -> tuple[int, int]:
    """(current streak, longest streak). The current streak may end today or yesterday."""
    longest = run = 0
    prev = None
    for d in sorted(active_days):
        run = run + 1 if prev is not None and d == prev + timedelta(days=1) else 1
        longest = max(longest, run)
        prev = d
    current = 0
    d = today if today in active_days else today - timedelta(days=1)
    while d in active_days:
        current += 1
        d -= timedelta(days=1)
    return current, longest


DIFF_RANK = {"easy": 0, "medium": 1, "hard": 2}


def _acceptance(db: Session) -> dict:
    """Share of Submits that passed. Runs are free practice and internal errors aren't
    the user's fault, so neither counts."""
    rows = db.execute(
        select(m.Submission.verdict, func.count())
        .where(m.Submission.mode == "submit", m.Submission.verdict != "internal_error")
        .group_by(m.Submission.verdict)
    ).all()
    submits = sum(n for _, n in rows)
    accepted = sum(n for v, n in rows if v == "passed")
    return {"submits": submits, "accepted": accepted,
            "pct": round(100 * accepted / submits) if submits else None}


def _problem_card(db: Session, p: m.Problem) -> dict:
    concept = db.scalar(
        select(m.Concept).join(m.ProblemConcept, m.ProblemConcept.concept_id == m.Concept.id)
        .where(m.ProblemConcept.problem_id == p.id, m.ProblemConcept.is_primary.is_(True))
    )
    return {"id": p.id, "number": p.number, "slug": p.slug, "title": p.title, "difficulty": p.difficulty,
            "concept": {"slug": concept.slug, "name": concept.name} if concept else None}


def _resume(db: Session) -> dict | None:
    """The unsolved problem the user touched most recently (what "Continue" opens)."""
    p = db.scalar(
        select(m.Problem).join(m.ProblemProgress, m.ProblemProgress.problem_id == m.Problem.id)
        .where(m.Problem.is_active.is_(True), m.ProblemProgress.status == "attempted")
        .order_by(func.coalesce(m.ProblemProgress.last_attempt_at, m.ProblemProgress.first_opened_at).desc())
        .limit(1)
    )
    return _problem_card(db, p) if p else None


def _up_next(db: Session, resume: dict | None, recommended: dict | None, limit: int = 3) -> list[dict]:
    """Resume first, then the recommendation, then more unsolved problems from the same
    concept (easiest first). Problems queued for review are left to the Review card."""
    out: list[dict] = []
    seen: set[str] = set()

    def add(card: dict | None) -> None:
        if card and card["slug"] not in seen and len(out) < limit:
            out.append(card)
            seen.add(card["slug"])

    add(resume)
    if recommended:
        add(_problem_card(db, db.scalar(select(m.Problem).where(m.Problem.slug == recommended["slug"]))))
    focus = (recommended or {}).get("concept") or (resume or {}).get("concept")
    if focus and len(out) < limit:
        queued = set(db.scalars(select(m.ReviewItem.item_id).where(
            m.ReviewItem.item_type == "problem", m.ReviewItem.status == "active")))
        rows = db.scalars(
            select(m.Problem)
            .join(m.ProblemConcept, (m.ProblemConcept.problem_id == m.Problem.id) & m.ProblemConcept.is_primary.is_(True))
            .join(m.Concept, m.Concept.id == m.ProblemConcept.concept_id)
            .outerjoin(m.ProblemProgress, m.ProblemProgress.problem_id == m.Problem.id)
            .where(m.Problem.is_active.is_(True), m.Concept.slug == focus["slug"],
                   func.coalesce(m.ProblemProgress.status, "new").in_(("new", "attempted")))
        ).all()
        for p in sorted(rows, key=lambda p: (DIFF_RANK.get(p.difficulty, 3), p.id)):
            if p.id not in queued:
                add(_problem_card(db, p))
    return out


def dashboard(db: Session, now: datetime | None = None) -> dict:
    now = now or utcnow()
    tz = learning.user_tz(db)
    settings = learning.get_user_settings(db)
    today = local_day(now, tz)
    subs, solved, seconds = _activity_days(db, tz, start_of_local_day(today - timedelta(days=400), tz))
    current, longest = _streaks(set(subs), today)
    concepts = learning.concept_overview(db)
    weak = sorted((c for c in concepts if c["weak"]), key=lambda c: c["score"])[:3]
    started = [c for c in concepts if c["attempts"]]
    recommended = learning.recommend(db, now)
    resume = _resume(db)
    week = [today - timedelta(days=k) for k in range(6, -1, -1)]
    return {
        "today": today.isoformat(),
        "timezone": settings.timezone,
        "due_reviews": learning.due_reviews(db, now),
        "recommended": recommended,
        "resume": resume,
        "up_next": _up_next(db, resume, recommended),
        "acceptance": _acceptance(db),
        "sessions_total": db.scalar(select(func.count()).select_from(m.WorkSession)) or 0,
        "week_minutes": [{"date": d.isoformat(), "minutes": round(seconds.get(d, 0) / 60)} for d in week],
        "weak_concepts": weak,
        "concepts_started": len(started),
        "concepts_mastered": sum(1 for c in concepts if c["mastered"]),
        "concepts_total": len(concepts),
        "goal": {"daily": settings.daily_goal, "solved_today": solved.get(today, 0),
                 "minutes_today": round(seconds.get(today, 0) / 60)},
        "streak": {"current": current, "longest": longest},
        "progress": _solved_counts(db),
    }


def progress(db: Session, now: datetime | None = None, weeks: int = 12) -> dict:
    now = now or utcnow()
    tz = learning.user_tz(db)
    today = local_day(now, tz)
    first_day = today - timedelta(days=364)
    subs, solved, seconds = _activity_days(db, tz, start_of_local_day(first_day, tz))
    current, longest = _streaks(set(subs), today)

    heatmap = []
    d = first_day
    while d <= today:
        heatmap.append({"date": d.isoformat(), "submissions": subs.get(d, 0), "solved": solved.get(d, 0)})
        d += timedelta(days=1)

    # Weeks start on Monday.
    this_monday = today - timedelta(days=today.weekday())
    weekly = []
    for i in range(weeks - 1, -1, -1):
        start = this_monday - timedelta(weeks=i)
        days = [start + timedelta(days=k) for k in range(7)]
        weekly.append({
            "week_start": start.isoformat(),
            "solved": sum(solved.get(x, 0) for x in days),
            "minutes": round(sum(seconds.get(x, 0) for x in days) / 60),
            "submissions": sum(subs.get(x, 0) for x in days),
        })

    lists = []
    rows = db.execute(
        select(m.Problem.lists, func.coalesce(m.ProblemProgress.status, "new"))
        .outerjoin(m.ProblemProgress, m.ProblemProgress.problem_id == m.Problem.id)
        .where(m.Problem.is_active.is_(True))
    ).all()
    for key, label in TRACKED_LISTS.items():
        in_list = [st for lst, st in rows if key in (lst or [])]
        lists.append({"key": key, "name": label, "total": len(in_list),
                      "solved": sum(1 for st in in_list if st in ("solved", "mastered"))})

    return {
        "today": today.isoformat(),
        "progress": _solved_counts(db),
        "acceptance": _acceptance(db),
        "concepts": learning.concept_overview(db),
        "heatmap": heatmap,
        "streak": {"current": current, "longest": longest,
                   "active_days": sum(1 for h in heatmap if h["submissions"])},
        "weekly": weekly,
        "lists": lists,
    }
