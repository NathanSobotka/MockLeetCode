"""Applies the learning algorithm to the database.

finish_session()   called once when a problem session ends (solved or gave up)
due_reviews()      reviews due by the end of the user's local today
recommend()        the next new problem to learn from
concept_overview() score / mastery / weakness for every concept
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import models as m
from app.db.base import utcnow
from app.learning.concepts import MasteryState, concept_score, is_weak, update_mastery
from app.learning.config import LearningConfig, get_config
from app.learning.schedule import end_of_today, is_clean, local_day, next_review, start_of_local_day
from app.learning.selection import (
    Candidate,
    ConceptView,
    ProblemView,
    choose_variant,
    recommend_next,
)
from app.learning.struggle import Attempt, LldAttempt, lld_struggle_breakdown, rubric_percent, struggle_breakdown

FINISHED = ("solved", "gave_up")


class SessionError(Exception):
    pass


# ------------------------------------------------------------------ settings


def timed_seconds(ws: m.WorkSession) -> int:
    """Active seconds since the session's timer was switched on (0 if it never was)."""
    if ws.timer_from_seconds is None:
        return 0
    return max(0, ws.active_seconds - ws.timer_from_seconds)


def get_user_settings(db: Session) -> m.Settings:
    row = db.get(m.Settings, 1)
    if row is None:
        row = m.Settings(id=1)
        db.add(row)
        db.flush()
    return row


def user_tz(db: Session) -> ZoneInfo:
    try:
        return ZoneInfo(get_user_settings(db).timezone or "UTC")
    except ZoneInfoNotFoundError:
        return ZoneInfo("UTC")


# ------------------------------------------------------------------ finishing a session


@dataclass
class ConceptChange:
    slug: str
    name: str
    score: float | None
    previous_score: float | None
    weak: bool
    clean_day_streak: int
    became_mastered: bool = False
    lost_mastery: bool = False


@dataclass
class FinishResult:
    session_id: int
    status: str
    struggle: int
    breakdown: dict
    clean: bool
    interval_days: int
    clean_streak: int
    next_review_at: datetime
    problem_status: str
    concepts: list[ConceptChange] = field(default_factory=list)
    variant_problem_slug: str | None = None


def queued_problem_ids(db: Session) -> set[int]:
    """Problems with an active review item (due or not). Reviews bring these back, so
    recommendations and variant picks skip them."""
    return set(db.scalars(select(m.ReviewItem.item_id).where(
        m.ReviewItem.item_type == "problem", m.ReviewItem.status == "active")))


def _concept_state(db: Session) -> tuple[dict[int, m.ConceptStat], dict[int, list[int]]]:
    """Every concept's stats row and its prerequisite ids (shared by overview and recommend)."""
    stats = {s.concept_id: s for s in db.scalars(select(m.ConceptStat))}
    prereqs: dict[int, list[int]] = {}
    for cid, pid in db.execute(select(m.ConceptPrereq.concept_id, m.ConceptPrereq.prereq_concept_id)):
        prereqs.setdefault(cid, []).append(pid)
    return stats, prereqs


def _recent_struggles(db: Session, concept_ids: list[int], limit: int) -> dict[int, tuple[list[int], int]]:
    """Per concept: the newest `limit` struggle scores of finished sessions on its problems, and how
    many such sessions exist. One query for all concepts: window functions rank the sessions
    within each concept (ROW_NUMBER) and count them (COUNT OVER) in the same pass."""
    part = m.ProblemConcept.concept_id
    ranked = (
        select(part.label("cid"), m.WorkSession.struggle_score.label("score"),
               func.row_number().over(partition_by=part,
                                      order_by=(m.WorkSession.ended_at.desc(), m.WorkSession.id.desc())).label("rn"),
               func.count().over(partition_by=part).label("total"))
        .join(m.ProblemConcept, m.ProblemConcept.problem_id == m.WorkSession.problem_id)
        .where(part.in_(concept_ids), m.WorkSession.status.in_(FINISHED), m.WorkSession.struggle_score.is_not(None))
        .subquery()
    )
    out: dict[int, tuple[list[int], int]] = {cid: ([], 0) for cid in concept_ids}
    for cid, score, total in db.execute(
        select(ranked.c.cid, ranked.c.score, ranked.c.total).where(ranked.c.rn <= limit).order_by(ranked.c.cid, ranked.c.rn)
    ):
        out[cid] = (out[cid][0] + [score], total)
    return out


def _apply_schedule(
    db: Session, item_type: str, item_id: int, score: int, gave_up: bool, now: datetime,
    tz: ZoneInfo, cfg: LearningConfig, session_ref: str, concept_id: int | None = None,
):
    """Create/update the item's scheduled review and log it. Same rules for problems and LLD."""
    item = db.scalar(select(m.ReviewItem).where(
        m.ReviewItem.item_type == item_type, m.ReviewItem.item_id == item_id, m.ReviewItem.reason == "scheduled"))
    sched = next_review(score, item.clean_streak if item else 0, now, tz, cfg, gave_up)
    if item is None:
        item = m.ReviewItem(item_type=item_type, item_id=item_id, reason="scheduled", concept_id=concept_id)
        db.add(item)
    item.due_at = sched.due_at
    item.interval_days = sched.interval_days
    item.clean_streak = sched.clean_streak
    item.last_struggle = score
    item.status = "active"
    db.flush()
    db.add(m.ReviewLog(review_item_id=item.id, session_ref=session_ref,
                       struggle_score=score, new_interval_days=sched.interval_days))
    return item, sched


def finish_session(
    db: Session,
    session_id: int,
    outcome: str,
    confidence: int | None = None,
    now: datetime | None = None,
    cfg: LearningConfig | None = None,
) -> FinishResult:
    """Score a finished session and update reviews, progress and concept stats.
    Commits. Raises SessionError for invalid requests."""
    cfg = cfg or get_config()
    now = now or utcnow()
    if outcome not in FINISHED:
        raise SessionError("outcome must be 'solved' or 'gave_up'")
    if confidence is not None and confidence not in (0, 1, 2):
        raise SessionError("confidence must be 0, 1 or 2")

    ws = db.get(m.WorkSession, session_id)
    if ws is None:
        raise SessionError("session not found")
    if ws.status != "in_progress":
        raise SessionError(f"session already {ws.status}")
    problem = db.get(m.Problem, ws.problem_id)
    assert problem is not None
    gave_up = outcome == "gave_up"
    if not gave_up:
        passed = db.scalar(
            select(func.count()).select_from(m.Submission).where(
                m.Submission.session_id == ws.id, m.Submission.mode == "submit", m.Submission.verdict == "passed"
            )
        )
        if not passed:
            raise SessionError("a session can only be marked solved after a passing Submit")

    tz = user_tz(db)
    today = local_day(now, tz)

    # 1. struggle score ------------------------------------------------------
    bd = struggle_breakdown(
        Attempt(
            difficulty=problem.difficulty,
            max_help_level=ws.max_help_level,
            failed_submissions=ws.failed_submissions,
            # Only timed time counts toward overtime; an untimed session never gets overtime points.
            active_seconds=timed_seconds(ws),
            confidence=None if gave_up else confidence,
            gave_up=gave_up,
        ),
        cfg,
    )
    ws.status = outcome
    ws.ended_at = now
    ws.confidence = None if gave_up else confidence
    ws.struggle_score = bd.total
    clean = is_clean(bd.total, cfg, gave_up)

    # The problem's concepts (primary first): used for scheduling and step 4.
    links = db.execute(
        select(m.Concept, m.ProblemConcept.is_primary)
        .join(m.ProblemConcept, m.ProblemConcept.concept_id == m.Concept.id)
        .where(m.ProblemConcept.problem_id == problem.id)
        .order_by(m.ProblemConcept.is_primary.desc())
    ).all()
    primary_id = next((c.id for c, is_primary in links if is_primary), None)

    # 2. schedule the problem's review ---------------------------------------
    item, sched = _apply_schedule(db, "problem", problem.id, bd.total, gave_up, now, tz, cfg,
                                  f"work:{ws.id}", concept_id=primary_id)

    # Any open variant for this problem has now been practiced: retire it.
    for v in db.scalars(select(m.ReviewItem).where(
        m.ReviewItem.item_type == "problem", m.ReviewItem.item_id == problem.id,
        m.ReviewItem.reason == "variant", m.ReviewItem.status == "active",
    )):
        v.status = "retired"
        v.last_struggle = bd.total
        db.add(m.ReviewLog(review_item_id=v.id, session_ref=f"work:{ws.id}",
                           struggle_score=bd.total, new_interval_days=0))

    # 3. problem progress ------------------------------------------------------
    prog = db.get(m.ProblemProgress, problem.id)
    if prog is None:
        prog = m.ProblemProgress(problem_id=problem.id)
        db.add(prog)
    if sched.clean_streak >= cfg.schedule.problem_mastered_streak:
        prog.status = "mastered"
    elif prog.first_solved_at is not None or not gave_up:
        prog.status = "solved"
    else:
        prog.status = "attempted"
    db.flush()

    # 4. concept scores and mastery -------------------------------------------
    changes: list[ConceptChange] = []
    ids = [c.id for c, _ in links]
    stats = {s.concept_id: s for s in db.scalars(select(m.ConceptStat).where(m.ConceptStat.concept_id.in_(ids)))}
    recent = _recent_struggles(db, ids, cfg.concepts.recent_attempts)
    weak_primary: m.Concept | None = None
    for concept, is_primary in links:
        stat = stats.get(concept.id)
        if stat is None:
            stat = m.ConceptStat(concept_id=concept.id, attempts=0, clean_day_streak=0)
            db.add(stat)
        previous = stat.score
        scores, total = recent[concept.id]
        stat.score = concept_score(scores, cfg)
        stat.attempts = total
        upd = update_mastery(
            MasteryState(stat.clean_day_streak or 0, stat.last_clean_day, stat.mastered_at is not None),
            clean, today, cfg,
        )
        stat.clean_day_streak = upd.state.clean_day_streak
        stat.last_clean_day = upd.state.last_clean_day
        if upd.became_mastered:
            stat.mastered_at = now
        elif not upd.state.mastered:
            stat.mastered_at = None
        stat.updated_at = now
        if stat.score is not None:
            db.add(m.ConceptScoreHistory(concept_id=concept.id, score=stat.score, at=now))
        weak = is_weak(stat.score, stat.attempts, cfg)
        if weak and is_primary:
            weak_primary = concept
        changes.append(ConceptChange(concept.slug, concept.name, stat.score, previous, weak,
                                     stat.clean_day_streak, upd.became_mastered, upd.lost_mastery))
    db.flush()

    # 5. weak concept -> also schedule a different problem with that concept ----
    variant_slug = None
    if weak_primary is not None:
        variant_slug = _maybe_schedule_variant(db, problem, weak_primary, item, sched.due_day, tz, cfg, now)

    db.commit()
    return FinishResult(
        session_id=ws.id,
        status=outcome,
        struggle=bd.total,
        breakdown=asdict(bd),
        clean=clean,
        interval_days=sched.interval_days,
        clean_streak=sched.clean_streak,
        next_review_at=sched.due_at,
        problem_status=prog.status,
        concepts=changes,
        variant_problem_slug=variant_slug,
    )


def _maybe_schedule_variant(db: Session, problem: m.Problem, concept: m.Concept, origin: m.ReviewItem,
                            origin_due_day, tz: ZoneInfo, cfg: LearningConfig, now: datetime) -> str | None:
    open_count = db.scalar(
        select(func.count()).select_from(m.ReviewItem).where(
            m.ReviewItem.reason == "variant", m.ReviewItem.status == "active",
            m.ReviewItem.concept_id == concept.id,
        )
    ) or 0
    if open_count >= cfg.variants.max_open_per_concept:
        return None

    rows = db.execute(
        select(m.Problem.id, m.Problem.difficulty, m.ProblemProgress.first_solved_at)
        .join(m.ProblemConcept, m.ProblemConcept.problem_id == m.Problem.id)
        .outerjoin(m.ProblemProgress, m.ProblemProgress.problem_id == m.Problem.id)
        .where(m.ProblemConcept.concept_id == concept.id, m.ProblemConcept.is_primary.is_(True),
               m.Problem.is_active.is_(True))
    ).all()
    last_seen = dict(db.execute(
        select(m.WorkSession.problem_id, func.max(m.WorkSession.started_at))
        .where(m.WorkSession.problem_id.in_([r[0] for r in rows])).group_by(m.WorkSession.problem_id)
    ).all())
    candidates = [
        Candidate(pid, diff, concept.id, solved=solved_at is not None, last_seen_at=last_seen.get(pid))
        for pid, diff, solved_at in rows
    ]
    # Don't pick problems already in the review queue.
    pick = choose_variant(problem.id, problem.difficulty, concept.id, candidates, exclude=queued_problem_ids(db))
    if pick is None:
        return None
    due_day = origin_due_day + timedelta(days=cfg.variants.offset_days)
    db.add(m.ReviewItem(
        item_type="problem", item_id=pick, reason="variant", status="active",
        due_at=start_of_local_day(due_day, tz),
        interval_days=(due_day - local_day(now, tz)).days,
        clean_streak=0, origin_item_id=origin.id, concept_id=concept.id,
    ))
    db.flush()
    return db.scalar(select(m.Problem.slug).where(m.Problem.id == pick))


# ------------------------------------------------------------------ LLD sessions


@dataclass
class LldFinishResult:
    session_id: int
    status: str
    struggle: int
    breakdown: dict
    rubric_pct: float | None
    clean: bool
    interval_days: int
    clean_streak: int
    next_review_at: datetime
    mastered: bool


def finish_lld_session(
    db: Session,
    session_id: int,
    outcome: str,
    rubric_scores: dict | None = None,
    confidence: int | None = None,
    now: datetime | None = None,
    cfg: LearningConfig | None = None,
) -> LldFinishResult:
    """Score a finished LLD interview and schedule its review (same table as problems).
    'solved' needs the interviewer's rubric scores; 'gave_up' scores 100. Commits."""
    cfg = cfg or get_config()
    now = now or utcnow()
    if outcome not in FINISHED:
        raise SessionError("outcome must be 'solved' or 'gave_up'")
    if confidence is not None and confidence not in (0, 1, 2):
        raise SessionError("confidence must be 0, 1 or 2")
    ls = db.get(m.LldSession, session_id)
    if ls is None:
        raise SessionError("session not found")
    if ls.status != "in_progress":
        raise SessionError(f"session already {ls.status}")
    gave_up = outcome == "gave_up"
    pct = None
    if not gave_up:
        if not rubric_scores:
            raise SessionError("a completed LLD session needs rubric scores")
        pct = rubric_percent(rubric_scores, cfg)
        ls.rubric_scores = rubric_scores
        ls.rubric_pct = pct

    bd = lld_struggle_breakdown(
        LldAttempt(rubric_pct=pct if pct is not None else 0.0, max_help_level=ls.max_help_level,
                   active_seconds=ls.active_seconds, confidence=None if gave_up else confidence, gave_up=gave_up),
        cfg,
    )
    ls.status = outcome
    ls.ended_at = now
    ls.current_stage = "done"
    ls.confidence = None if gave_up else confidence
    ls.struggle_score = bd.total

    item, sched = _apply_schedule(db, "lld", ls.question_id, bd.total, gave_up, now, user_tz(db), cfg, f"lld:{ls.id}")
    db.commit()
    return LldFinishResult(
        session_id=ls.id, status=outcome, struggle=bd.total, breakdown=asdict(bd), rubric_pct=pct,
        clean=is_clean(bd.total, cfg, gave_up), interval_days=sched.interval_days,
        clean_streak=sched.clean_streak, next_review_at=sched.due_at,
        mastered=sched.clean_streak >= cfg.schedule.problem_mastered_streak,
    )


# ------------------------------------------------------------------ queries


def due_reviews(db: Session, now: datetime | None = None) -> list[dict]:
    """Active review items (problems and LLD) due by the end of the user's local today, oldest first."""
    now = now or utcnow()
    tz = user_tz(db)
    cutoff = end_of_today(now, tz)
    today = local_day(now, tz)
    due = (m.ReviewItem.status == "active", m.ReviewItem.due_at < cutoff)
    rows = [
        ("problem", item, p.slug, p.title, p.difficulty)
        for item, p in db.execute(
            select(m.ReviewItem, m.Problem)
            .join(m.Problem, m.Problem.id == m.ReviewItem.item_id)
            .where(m.ReviewItem.item_type == "problem", *due, m.Problem.is_active.is_(True))
        ).all()
    ] + [
        ("lld", item, q.slug, q.title, q.difficulty)
        for item, q in db.execute(
            select(m.ReviewItem, m.LldQuestion)
            .join(m.LldQuestion, m.LldQuestion.id == m.ReviewItem.item_id)
            .where(m.ReviewItem.item_type == "lld", *due)
        ).all()
    ]
    rows.sort(key=lambda r: (r[1].due_at, r[1].id))
    out = []
    for kind, item, slug, title, difficulty in rows:
        due_day = local_day(item.due_at, tz)
        out.append({
            "review_item_id": item.id,
            "item_type": kind,
            "slug": slug,
            "title": title,
            "difficulty": difficulty,
            "reason": item.reason,
            "last_struggle": item.last_struggle,
            "interval_days": item.interval_days,
            "due_day": due_day.isoformat(),
            "days_overdue": max((today - due_day).days, 0),
        })
    return out


def concept_overview(db: Session, cfg: LearningConfig | None = None) -> list[dict]:
    cfg = cfg or get_config()
    stats, prereqs = _concept_state(db)
    counts = dict(db.execute(
        select(m.ProblemConcept.concept_id, func.count())
        .join(m.Problem, m.Problem.id == m.ProblemConcept.problem_id)
        .where(m.Problem.is_active.is_(True)).group_by(m.ProblemConcept.concept_id)
    ).all())
    solved = dict(db.execute(
        select(m.ProblemConcept.concept_id, func.count())
        .join(m.ProblemProgress, m.ProblemProgress.problem_id == m.ProblemConcept.problem_id)
        .join(m.Problem, m.Problem.id == m.ProblemConcept.problem_id)
        .where(m.ProblemProgress.status.in_(("solved", "mastered")), m.Problem.is_active.is_(True))
        .group_by(m.ProblemConcept.concept_id)
    ).all())
    out = []
    concepts = list(db.scalars(select(m.Concept).order_by(m.Concept.roadmap_order)))
    practiced = {c.id for c in concepts if (stats.get(c.id) and (stats[c.id].attempts or stats[c.id].mastered_at))}
    for c in concepts:
        s = stats.get(c.id)
        score = s.score if s else None
        attempts = s.attempts if s else 0
        mastered = bool(s and s.mastered_at)
        weak = is_weak(score, attempts, cfg)
        unlocked = all(p in practiced for p in prereqs.get(c.id, []))
        status = (
            "mastered" if mastered else
            "weak" if weak else
            "in_progress" if attempts else
            "available" if unlocked else
            "locked"
        )
        out.append({
            "slug": c.slug, "name": c.name, "tier": c.tier, "order": c.roadmap_order,
            "score": score, "attempts": attempts, "mastered": mastered, "weak": weak,
            "clean_day_streak": s.clean_day_streak if s else 0, "status": status,
            "problem_count": counts.get(c.id, 0), "solved_count": solved.get(c.id, 0),
            "prereqs": [x.slug for x in concepts if x.id in prereqs.get(c.id, [])],
        })
    return out


def recommend(db: Session, now: datetime | None = None, cfg: LearningConfig | None = None) -> dict | None:
    cfg = cfg or get_config()
    stats, prereqs = _concept_state(db)
    concepts = [
        ConceptView(
            c.id, c.roadmap_order, tuple(prereqs.get(c.id, [])),
            stats[c.id].score if c.id in stats else None,
            stats[c.id].attempts if c.id in stats else 0,
            bool(c.id in stats and stats[c.id].mastered_at),
        )
        for c in db.scalars(select(m.Concept))
    ]
    clean_below = cfg.schedule.clean_below
    clean_counts = dict(db.execute(
        select(m.WorkSession.problem_id, func.count())
        .where(m.WorkSession.status == "solved", m.WorkSession.struggle_score < clean_below)
        .group_by(m.WorkSession.problem_id)
    ).all())
    rows = db.execute(
        select(m.Problem.id, m.Problem.difficulty, m.ProblemConcept.concept_id,
               func.coalesce(m.ProblemProgress.status, "new"))
        .join(m.ProblemConcept, (m.ProblemConcept.problem_id == m.Problem.id) & m.ProblemConcept.is_primary.is_(True))
        .outerjoin(m.ProblemProgress, m.ProblemProgress.problem_id == m.Problem.id)
        .where(m.Problem.is_active.is_(True))
    ).all()
    problems = [ProblemView(pid, d, cid, st, clean_counts.get(pid, 0)) for pid, d, cid, st in rows]
    rec = recommend_next(concepts, problems, cfg, excluded=queued_problem_ids(db))
    if rec is None:
        return None
    slug, title, difficulty, c_slug, c_name = db.execute(
        # One row of each table, pinned by id. Joined explicitly (not two FROMs) because SQLAlchemy
        # warns about a cartesian product otherwise, even though 1 x 1 is exactly the one row.
        select(m.Problem.slug, m.Problem.title, m.Problem.difficulty, m.Concept.slug, m.Concept.name)
        .join(m.Concept, m.Concept.id == rec.concept_id)
        .where(m.Problem.id == rec.problem_id)
    ).one()
    return {"slug": slug, "title": title, "difficulty": difficulty,
            "concept": {"slug": c_slug, "name": c_name}, "reason": rec.reason}
