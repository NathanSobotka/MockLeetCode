"""Dashboard and Progress page numbers.

Activity is bucketed by the user's local calendar day in Python (not SQL), so
the queries stay portable between SQLite and PostgreSQL.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.db import models as m
from app.db.base import utcnow
from app.learning import service as learning
from app.learning.schedule import local_day, start_of_local_day

DIFFS = ("easy", "medium", "hard")
SOLVED = ("solved", "mastered")
TRACKED_LISTS = {"blind75": "Blind 75", "neetcode150": "NeetCode 150"}


def _solved_counts(db: Session) -> dict:
    """One GROUP BY (difficulty, status) instead of a query per number."""
    n: Counter = Counter()
    for diff, status, count in db.execute(
        select(m.Problem.difficulty, func.coalesce(m.ProblemProgress.status, "new"), func.count())
        .outerjoin(m.ProblemProgress, m.ProblemProgress.problem_id == m.Problem.id)
        .where(m.Problem.is_active.is_(True)).group_by(m.Problem.difficulty, m.ProblemProgress.status)
    ):
        n[diff] += count
        n[status] += count
        if status in SOLVED:
            n[(diff, "solved")] += count
    return {
        "solved": n["solved"] + n["mastered"],
        "total": sum(n[d] for d in DIFFS),
        "attempted": n["attempted"],
        "mastered": n["mastered"],
        "by_difficulty": {d: {"solved": n[(d, "solved")], "total": n[d]} for d in DIFFS},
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


def _cards(db: Session, *where, order_by=(), limit: int | None = None) -> list[dict]:
    """Problem cards (with the primary concept) in one query: a row per active problem
    matching `where`. Joins progress so callers can filter or sort on it."""
    rows = db.execute(
        select(m.Problem.id, m.Problem.number, m.Problem.slug, m.Problem.title, m.Problem.difficulty,
               m.Concept.slug, m.Concept.name)
        .outerjoin(m.ProblemConcept, (m.ProblemConcept.problem_id == m.Problem.id) & m.ProblemConcept.is_primary.is_(True))
        .outerjoin(m.Concept, m.Concept.id == m.ProblemConcept.concept_id)
        .outerjoin(m.ProblemProgress, m.ProblemProgress.problem_id == m.Problem.id)
        .where(m.Problem.is_active.is_(True), *where).order_by(*order_by).limit(limit)
    ).all()
    return [{"id": pid, "number": num, "slug": slug, "title": title, "difficulty": diff,
             "concept": {"slug": cslug, "name": cname} if cslug else None}
            for pid, num, slug, title, diff, cslug, cname in rows]


def _resume(db: Session) -> dict | None:
    """The unsolved problem the user touched most recently (what "Continue" opens)."""
    cards = _cards(db, m.ProblemProgress.status == "attempted", limit=1, order_by=(
        func.coalesce(m.ProblemProgress.last_attempt_at, m.ProblemProgress.first_opened_at).desc(),))
    return cards[0] if cards else None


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
        add(next(iter(_cards(db, m.Problem.slug == recommended["slug"])), None))
    focus = (recommended or {}).get("concept") or (resume or {}).get("concept")
    if focus and len(out) < limit:
        # Easiest first; fetch just enough to fill the list even if resume/recommended reappear.
        easiest = case({"easy": 0, "medium": 1, "hard": 2}, value=m.Problem.difficulty, else_=3)
        for card in _cards(db, m.Concept.slug == focus["slug"],
                           func.coalesce(m.ProblemProgress.status, "new").in_(("new", "attempted")),
                           m.Problem.id.not_in(learning.queued_problem_ids(db)),
                           order_by=(easiest, m.Problem.id), limit=limit + len(out)):
            add(card)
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
                      "solved": sum(1 for st in in_list if st in SOLVED)})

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
