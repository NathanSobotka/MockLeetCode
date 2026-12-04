"""Read-only views for the Roadmap and History pages.

Nothing here changes data. Problem sessions and LLD sessions live in separate
tables; History merges them into one timeline. For a single user the counts
are small (hundreds to a few thousand rows), so merging and paging in Python
is simpler than a SQL UNION and plenty fast.
"""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import models as m
from app.learning import service as learning

TIERS = ("foundation", "core", "advanced")


# ------------------------------------------------------------------ roadmap


TRACKS = ("algorithms", "debugging", "refactoring", "patterns", "databases")
MODE_TRACK = {"solve": "algorithms", "debug": "debugging", "refactor": "refactoring", "pattern": "patterns", "sql": "databases"}


def roadmap(db: Session, track: str = "algorithms") -> dict:
    """One track's concepts grouped by tier, in roadmap order, with status and progress.

    `tracks` summarises every track (for the Roadmap's track switcher)."""
    rows = {c.slug: c for c in db.scalars(select(m.Concept))}
    overview = learning.concept_overview(db)
    owned = _primary_counts(db)
    groups: dict[str, list[dict]] = {t: [] for t in TIERS}
    per_track: dict[str, dict] = {t: {"track": t, "solved": 0, "total": 0, "concepts": 0} for t in TRACKS}
    for c in overview:
        row = rows.get(c["slug"])
        t = row.track if row else "algorithms"
        per_track.setdefault(t, {"track": t, "solved": 0, "total": 0, "concepts": 0})["concepts"] += 1
        if t == track:
            # Roadmap counts are a strict breakdown: each problem is counted ONCE, under its main
            # (primary) concept, and only in its own track. So concepts add up to their tier and
            # tiers add up to the track. `tagged_count` keeps the looser "tagged with it" number.
            total, solved = owned.get((c["slug"], t), (0, 0))
            groups.setdefault(c["tier"], []).append(
                c | {"description": row.description if row else "", "has_lesson": bool(row and row.lesson_md),
                     "tagged_count": c["problem_count"], "problem_count": total, "solved_count": solved})
    # Track totals count each problem ONCE (by its practice mode). Summing per-concept counts
    # would count a problem tagged with two concepts twice.
    solved_states = ("solved", "mastered")
    counts = db.execute(
        select(m.Problem.mode, func.count(m.Problem.id),
               func.count(m.ProblemProgress.problem_id).filter(m.ProblemProgress.status.in_(solved_states)))
        .outerjoin(m.ProblemProgress, m.ProblemProgress.problem_id == m.Problem.id)
        .where(m.Problem.is_active.is_(True))
        .group_by(m.Problem.mode)
    ).all()
    for mode, total, solved in counts:
        s = per_track.setdefault(MODE_TRACK.get(mode, "algorithms"), {"track": MODE_TRACK.get(mode, "algorithms"),
                                                                      "solved": 0, "total": 0, "concepts": 0})
        s["total"] += total
        s["solved"] += solved
    tiers = []
    for t, items in groups.items():
        if items:
            tiers.append({
                "tier": t,
                "solved": sum(i["solved_count"] for i in items),
                "total": sum(i["problem_count"] for i in items),
                "mastered": sum(1 for i in items if i["mastered"]),
                "concepts": items,
            })
    return {"track": track, "tiers": tiers, "tracks": [v for v in per_track.values() if v["concepts"]]}


def _primary_counts(db: Session) -> dict[tuple[str, str], tuple[int, int]]:
    """(concept slug, track) -> (active problems whose PRIMARY concept it is, how many are solved),
    counting only problems that belong to that track (a debug problem never counts for Arrays)."""
    solved_states = ("solved", "mastered")
    rows = db.execute(
        select(m.Concept.slug, m.Problem.mode, func.count(m.Problem.id),
               func.count(m.ProblemProgress.problem_id).filter(m.ProblemProgress.status.in_(solved_states)))
        .join(m.ProblemConcept, (m.ProblemConcept.concept_id == m.Concept.id) & m.ProblemConcept.is_primary.is_(True))
        .join(m.Problem, m.Problem.id == m.ProblemConcept.problem_id)
        .outerjoin(m.ProblemProgress, m.ProblemProgress.problem_id == m.Problem.id)
        .where(m.Problem.is_active.is_(True))
        .group_by(m.Concept.slug, m.Problem.mode)
    ).all()
    out: dict[tuple[str, str], tuple[int, int]] = {}
    for slug, mode, total, solved in rows:
        key = (slug, MODE_TRACK.get(mode, "algorithms"))
        t, s = out.get(key, (0, 0))
        out[key] = (t + total, s + solved)
    return out


# ------------------------------------------------------------------ history list


def _problem_rows(db: Session) -> list[dict]:
    sub_stats = {
        sid: (n, last)
        for sid, n, last in db.execute(
            select(m.Submission.session_id, func.count(), func.max(m.Submission.id))
            .where(m.Submission.mode == "submit").group_by(m.Submission.session_id)
        )
    }
    last_ids = [v[1] for v in sub_stats.values()]
    verdicts = dict(db.execute(select(m.Submission.id, m.Submission.verdict).where(m.Submission.id.in_(last_ids))).all()) if last_ids else {}
    rows = []
    q = (select(m.WorkSession, m.Problem.slug, m.Problem.title, m.Problem.difficulty)
         .join(m.Problem, m.Problem.id == m.WorkSession.problem_id))
    for ws, slug, title, diff in db.execute(q):
        n, last = sub_stats.get(ws.id, (0, None))
        # Opening a problem creates a session; skip ones with no real activity.
        if ws.status == "in_progress" and n == 0 and ws.active_seconds < 60:
            continue
        rows.append({
            "kind": "problem", "id": ws.id, "slug": slug, "title": title, "difficulty": diff,
            "status": ws.status, "started_at": ws.started_at, "ended_at": ws.ended_at,
            "active_seconds": ws.active_seconds, "struggle": ws.struggle_score,
            "max_help_level": ws.max_help_level, "submits": n,
            "last_verdict": verdicts.get(last) if last else None, "rubric_pct": None,
            "is_review": ws.review_item_id is not None,
        })
    return rows


def _lld_rows(db: Session) -> list[dict]:
    msgs = dict(db.execute(
        select(m.LldMessage.lld_session_id, func.count()).where(m.LldMessage.role == "user")
        .group_by(m.LldMessage.lld_session_id)
    ).all())
    rows = []
    q = (select(m.LldSession, m.LldQuestion.slug, m.LldQuestion.title, m.LldQuestion.difficulty)
         .join(m.LldQuestion, m.LldQuestion.id == m.LldSession.question_id))
    for ls, slug, title, diff in db.execute(q):
        answers = msgs.get(ls.id, 0)
        if ls.status == "in_progress" and answers == 0:
            continue
        rows.append({
            "kind": "lld", "id": ls.id, "slug": slug, "title": title, "difficulty": diff,
            "status": ls.status, "started_at": ls.started_at, "ended_at": ls.ended_at,
            "active_seconds": ls.active_seconds, "struggle": ls.struggle_score,
            "max_help_level": ls.max_help_level, "submits": answers,
            "last_verdict": None, "rubric_pct": ls.rubric_pct,
            "is_review": ls.review_item_id is not None,
        })
    return rows


def history(db: Session, kind: str | None = None, status: str | None = None,
            limit: int = 50, offset: int = 0) -> dict:
    rows = []
    if kind in (None, "problem"):
        rows += _problem_rows(db)
    if kind in (None, "lld"):
        rows += _lld_rows(db)
    if status:
        rows = [r for r in rows if r["status"] == status]
    rows.sort(key=lambda r: (r["started_at"], r["id"]), reverse=True)
    page = rows[offset:offset + limit]
    for r in page:
        r["started_at"] = r["started_at"].isoformat()
        r["ended_at"] = r["ended_at"].isoformat() if r["ended_at"] else None
    return {"total": len(rows), "items": page}


# ------------------------------------------------------------------ one problem session


def problem_session_detail(db: Session, session_id: int) -> dict | None:
    ws = db.get(m.WorkSession, session_id)
    if ws is None:
        return None
    p = db.get(m.Problem, ws.problem_id)
    assert p is not None
    subs = list(db.scalars(select(m.Submission).where(m.Submission.session_id == ws.id).order_by(m.Submission.id)))
    reviews = {r.submission_id: r.review for r in db.scalars(
        select(m.CodeReview).where(m.CodeReview.submission_id.in_([s.id for s in subs])))} if subs else {}
    log = db.scalar(select(m.ReviewLog).where(m.ReviewLog.session_ref == f"work:{ws.id}")
                    .order_by(m.ReviewLog.id).limit(1))
    return {
        "kind": "problem",
        "id": ws.id,
        "problem": {"slug": p.slug, "title": p.title, "difficulty": p.difficulty},
        "status": ws.status,
        "started_at": ws.started_at.isoformat(),
        "ended_at": ws.ended_at.isoformat() if ws.ended_at else None,
        "active_seconds": ws.active_seconds,
        "struggle": ws.struggle_score,
        "confidence": ws.confidence,
        "max_help_level": ws.max_help_level,
        "failed_submissions": ws.failed_submissions,
        "scheduled": {"interval_days": log.new_interval_days, "at": log.created_at.isoformat()} if log else None,
        "submissions": [{
            "id": s.id, "mode": s.mode, "verdict": s.verdict, "passed": s.passed, "total": s.total,
            "runtime_ms": s.runtime_ms, "language": s.language, "code": s.code,
            "failing_case": s.failing_case, "created_at": s.created_at.isoformat(),
            "review": reviews.get(s.id),
        } for s in subs],
    }


# ------------------------------------------------------------------ trends


def trends(db: Session, concept_limit: int = 8) -> dict:
    """Struggle per finished session over time, and concept score history."""
    points = []
    for ws, title in db.execute(
        select(m.WorkSession, m.Problem.title).join(m.Problem, m.Problem.id == m.WorkSession.problem_id)
        .where(m.WorkSession.struggle_score.is_not(None), m.WorkSession.ended_at.is_not(None))
    ):
        points.append({"kind": "problem", "id": ws.id, "title": title, "at": ws.ended_at, "struggle": ws.struggle_score})
    for ls, title in db.execute(
        select(m.LldSession, m.LldQuestion.title).join(m.LldQuestion, m.LldQuestion.id == m.LldSession.question_id)
        .where(m.LldSession.struggle_score.is_not(None), m.LldSession.ended_at.is_not(None))
    ):
        points.append({"kind": "lld", "id": ls.id, "title": title, "at": ls.ended_at, "struggle": ls.struggle_score})
    points.sort(key=lambda p: p["at"])
    for p in points:
        p["at"] = p["at"].isoformat()

    # Concept score history: the most-practiced concepts, so the chart stays readable.
    counts = db.execute(
        select(m.ConceptScoreHistory.concept_id, func.count()).group_by(m.ConceptScoreHistory.concept_id)
        .order_by(func.count().desc()).limit(concept_limit)
    ).all()
    ids = [cid for cid, _ in counts]
    names = {c.id: (c.slug, c.name) for c in db.scalars(select(m.Concept).where(m.Concept.id.in_(ids)))} if ids else {}
    series = []
    for cid in ids:
        pts = db.scalars(select(m.ConceptScoreHistory).where(m.ConceptScoreHistory.concept_id == cid)
                         .order_by(m.ConceptScoreHistory.at, m.ConceptScoreHistory.id))
        slug, name = names[cid]
        series.append({"slug": slug, "name": name,
                       "points": [{"at": h.at.isoformat(), "score": round(h.score, 1)} for h in pts]})
    return {"struggle": points, "concepts": series}
