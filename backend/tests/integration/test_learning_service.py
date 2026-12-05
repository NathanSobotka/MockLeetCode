"""finish_session / due_reviews / recommend against a real (migrated) DB with
small synthetic problems. No sandbox needed: passing submits are inserted."""
from datetime import datetime, timedelta, timezone

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import BACKEND_DIR
from app.db import models as m
from app.db.session import make_engine
from app.learning import service as svc
from app.services import stats
from tests.conftest import QueryCounter

UTC = timezone.utc
T0 = datetime(2026, 3, 2, 15, 0, tzinfo=UTC)  # Monday 10:00 in New York


@pytest.fixture
def db(tmp_path):
    engine = make_engine(f"sqlite:///{(tmp_path / 'learn.db').as_posix()}")
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")
    with Session(engine, expire_on_commit=False) as s:
        s.add(m.Settings(id=1, timezone="America/New_York"))
        arrays = m.Concept(slug="arrays", name="Arrays", roadmap_order=1, tier="foundation")
        window = m.Concept(slug="sliding-window", name="Sliding Window", roadmap_order=2, tier="core")
        s.add_all([arrays, window])
        s.flush()
        s.add(m.ConceptPrereq(concept_id=window.id, prereq_concept_id=arrays.id))
        for slug, diff, primary, extra in [
            ("arr-easy-1", "easy", arrays, None),
            ("arr-easy-2", "easy", arrays, None),
            ("arr-medium", "medium", arrays, None),
            ("win-easy", "easy", window, arrays),
            ("win-medium", "medium", window, arrays),
            ("win-hard", "hard", window, None),
        ]:
            p = m.Problem(slug=slug, title=slug, difficulty=diff, description_md="", signature={},
                          starter_code={}, comparator={}, expected_time="O(n)", expected_space="O(1)",
                          content_hash=slug)
            s.add(p)
            s.flush()
            s.add(m.ProblemConcept(problem_id=p.id, concept_id=primary.id, is_primary=True))
            if extra:
                s.add(m.ProblemConcept(problem_id=p.id, concept_id=extra.id, is_primary=False))
        s.commit()
        yield s
    engine.dispose()


def pid(db, slug):
    return db.scalar(select(m.Problem.id).where(m.Problem.slug == slug))


def session(db, slug, *, minutes=10, help_level=0, fails=0, passed=True, started=T0):
    ws = m.WorkSession(problem_id=pid(db, slug), started_at=started, active_seconds=minutes * 60, timer_from_seconds=0,
                       max_help_level=help_level, failed_submissions=fails)
    db.add(ws)
    db.flush()
    if passed:
        db.add(m.Submission(session_id=ws.id, problem_id=ws.problem_id, language="python", code="",
                            mode="submit", verdict="passed", passed=1, total=1))
    db.commit()
    return ws.id


def item(db, slug, reason="scheduled"):
    return db.scalar(select(m.ReviewItem).where(m.ReviewItem.item_type == "problem",
                                                m.ReviewItem.item_id == pid(db, slug),
                                                m.ReviewItem.reason == reason))


# ------------------------------------------------------------------ finishing


def test_clean_solve_schedules_14_days_local(db):
    r = svc.finish_session(db, session(db, "arr-easy-1"), "solved", confidence=0, now=T0)
    assert r.struggle == 0 and r.clean and r.interval_days == 14
    # Due at local midnight 14 days later (EST, before DST starts on Mar 8 -> EDT = UTC-4)
    assert r.next_review_at == datetime(2026, 3, 16, 4, 0, tzinfo=UTC)
    prog = db.get(m.ProblemProgress, pid(db, "arr-easy-1"))
    assert prog.status == "solved"


def test_struggle_uses_all_inputs(db):
    # medium: help 3 (35) + 2 fails (10) + 70 min = 2x target (15) + not confident (15) = 75
    r = svc.finish_session(db, session(db, "arr-medium", minutes=70, help_level=3, fails=2),
                           "solved", confidence=2, now=T0)
    assert r.struggle == 75 and r.interval_days == 1


def test_give_up_scores_100_and_reviews_tomorrow(db):
    r = svc.finish_session(db, session(db, "arr-easy-1", passed=False), "gave_up", now=T0)
    assert r.struggle == 100 and r.interval_days == 1 and not r.clean
    assert db.get(m.ProblemProgress, pid(db, "arr-easy-1")).status == "attempted"


def test_cannot_mark_solved_without_passing_submit(db):
    with pytest.raises(svc.SessionError, match="passing Submit"):
        svc.finish_session(db, session(db, "arr-easy-1", passed=False), "solved", now=T0)


def test_cannot_finish_twice(db):
    sid = session(db, "arr-easy-1")
    svc.finish_session(db, sid, "solved", confidence=0, now=T0)
    with pytest.raises(svc.SessionError, match="already"):
        svc.finish_session(db, sid, "solved", confidence=0, now=T0)


def test_repeat_clean_solves_progress_and_master_problem(db):
    t = T0
    intervals = []
    for _ in range(3):
        r = svc.finish_session(db, session(db, "arr-easy-1", started=t), "solved", confidence=0, now=t)
        intervals.append(r.interval_days)
        t = r.next_review_at + timedelta(hours=12)
    assert intervals == [14, 30, 60]
    assert r.problem_status == "mastered"
    assert len(db.scalars(select(m.ReviewLog)).all()) == 3


def test_concept_mastery_needs_three_different_days(db):
    # Two clean solves on the same day count once.
    svc.finish_session(db, session(db, "arr-easy-1"), "solved", confidence=0, now=T0)
    svc.finish_session(db, session(db, "arr-easy-2"), "solved", confidence=0, now=T0 + timedelta(hours=1))
    stat = db.get(m.ConceptStat, db.scalar(select(m.Concept.id).where(m.Concept.slug == "arrays")))
    assert stat.clean_day_streak == 1 and stat.mastered_at is None
    svc.finish_session(db, session(db, "arr-medium"), "solved", confidence=0, now=T0 + timedelta(days=1))
    r = svc.finish_session(db, session(db, "arr-easy-1"), "solved", confidence=0, now=T0 + timedelta(days=2))
    arrays = next(c for c in r.concepts if c.slug == "arrays")
    assert arrays.became_mastered and arrays.clean_day_streak == 3


def test_secondary_concepts_are_scored_too(db):
    r = svc.finish_session(db, session(db, "win-easy"), "solved", confidence=0, now=T0)
    assert {c.slug for c in r.concepts} == {"sliding-window", "arrays"}


# ------------------------------------------------------------------ weak concept -> variant


def test_weak_concept_schedules_a_different_problem(db):
    r = svc.finish_session(db, session(db, "win-medium", passed=False), "gave_up", now=T0)
    window = next(c for c in r.concepts if c.slug == "sliding-window")
    assert window.weak and window.score == 0
    # Easier-or-equal, same primary concept, not the original: win-easy (never seen).
    assert r.variant_problem_slug == "win-easy"
    v = item(db, "win-easy", "variant")
    orig = item(db, "win-medium")
    assert v.due_at - orig.due_at == timedelta(days=1)
    assert v.origin_item_id == orig.id


def test_only_one_open_variant_per_concept(db):
    svc.finish_session(db, session(db, "win-medium", passed=False), "gave_up", now=T0)
    r2 = svc.finish_session(db, session(db, "win-hard", passed=False), "gave_up", now=T0)
    assert r2.variant_problem_slug is None
    variants = db.scalars(select(m.ReviewItem).where(m.ReviewItem.reason == "variant")).all()
    assert len(variants) == 1


def test_variant_retired_once_practiced(db):
    svc.finish_session(db, session(db, "win-medium", passed=False), "gave_up", now=T0)
    svc.finish_session(db, session(db, "win-easy"), "solved", confidence=0, now=T0 + timedelta(days=2))
    assert item(db, "win-easy", "variant").status == "retired"
    assert item(db, "win-easy").status == "active"  # now has its own schedule


# ------------------------------------------------------------------ queries


def test_due_reviews_uses_local_today(db):
    svc.finish_session(db, session(db, "arr-easy-1", passed=False), "gave_up", now=T0)  # due tomorrow
    assert svc.due_reviews(db, now=T0) == []
    tomorrow_morning = T0 + timedelta(days=1) - timedelta(hours=6)  # Tue 04:00 local
    due = svc.due_reviews(db, now=tomorrow_morning)
    assert [d["slug"] for d in due] == ["arr-easy-1"]
    later = svc.due_reviews(db, now=T0 + timedelta(days=4))
    assert later[0]["days_overdue"] == 3


def test_recommendation_flow(db):
    # Beginner: first roadmap concept (arrays), easy first.
    r = svc.recommend(db, now=T0)
    assert r["concept"]["slug"] == "arrays" and r["difficulty"] == "easy"
    # Two clean easy solves step up to medium.
    svc.finish_session(db, session(db, "arr-easy-1"), "solved", confidence=0, now=T0)
    svc.finish_session(db, session(db, "arr-easy-2"), "solved", confidence=0, now=T0)
    r = svc.recommend(db, now=T0)
    assert r["slug"] == "arr-medium"


def test_recommendation_skips_problems_due_for_review(db):
    svc.finish_session(db, session(db, "arr-easy-1", passed=False), "gave_up", now=T0)
    r = svc.recommend(db, now=T0 + timedelta(days=1))
    assert r["slug"] != "arr-easy-1"


def test_concept_overview_statuses(db):
    ov = {c["slug"]: c for c in svc.concept_overview(db)}
    assert ov["arrays"]["status"] == "available" and ov["sliding-window"]["status"] == "locked"
    svc.finish_session(db, session(db, "arr-easy-1", passed=False), "gave_up", now=T0)
    ov = {c["slug"]: c for c in svc.concept_overview(db)}
    assert ov["arrays"]["status"] == "weak"
    assert ov["sliding-window"]["status"] == "available"  # prereq now practiced


# ------------------------------------------------------------------ LLD


ALL = {"requirements": 4, "class_design": 4, "solid": 4, "extensibility": 4, "edge_cases": 4}


def lld(db, *, minutes=30, help_level=0, qid=None):
    if qid is None:
        q = db.scalar(select(m.LldQuestion).where(m.LldQuestion.slug == "parking-lot"))
        if q is None:
            q = m.LldQuestion(slug="parking-lot", title="Parking Lot", difficulty="medium", prompt_md="",
                              stages={}, rubric={}, new_requirement_md="", reference_design_md="", content_hash="x")
            db.add(q)
            db.flush()
        qid = q.id
    ls = m.LldSession(question_id=qid, active_seconds=minutes * 60, max_help_level=help_level)
    db.add(ls)
    db.commit()
    return ls.id, qid


def test_lld_clean_interview_schedules_14_days(db):
    sid, qid = lld(db)
    r = svc.finish_lld_session(db, sid, "solved", rubric_scores=ALL, confidence=0, now=T0)
    assert r.struggle == 0 and r.rubric_pct == 1.0 and r.clean and r.interval_days == 14
    ls = db.get(m.LldSession, sid)
    assert ls.status == "solved" and ls.current_stage == "done" and ls.struggle_score == 0
    item = db.scalar(select(m.ReviewItem).where(m.ReviewItem.item_type == "lld"))
    assert item.item_id == qid and item.reason == "scheduled"
    log = db.scalar(select(m.ReviewLog).where(m.ReviewLog.review_item_id == item.id))
    assert log.session_ref == f"lld:{sid}"


def test_lld_weak_rubric_help_and_overtime(db):
    # rubric 40% -> 30, help level 2 -> 20, 90 min = 2x target -> 15, unsure -> 5  = 70 -> 3 days
    sid, _ = lld(db, minutes=90, help_level=2)
    scores = {"requirements": 2, "class_design": 2, "solid": 1, "extensibility": 2, "edge_cases": 1}
    r = svc.finish_lld_session(db, sid, "solved", rubric_scores=scores, confidence=1, now=T0)
    assert r.breakdown["rubric"] == 30 and r.struggle == 70 and r.interval_days == 3


def test_lld_give_up_and_validation(db):
    sid, _ = lld(db)
    with pytest.raises(svc.SessionError, match="rubric"):
        svc.finish_lld_session(db, sid, "solved", now=T0)
    r = svc.finish_lld_session(db, sid, "gave_up", now=T0)
    assert r.struggle == 100 and r.interval_days == 1 and r.rubric_pct is None
    with pytest.raises(svc.SessionError, match="already"):
        svc.finish_lld_session(db, sid, "gave_up", now=T0)


def test_lld_progression_and_mastery(db):
    t, qid = T0, None
    intervals = []
    for _ in range(3):
        sid, qid = lld(db, qid=qid)
        r = svc.finish_lld_session(db, sid, "solved", rubric_scores=ALL, confidence=0, now=t)
        intervals.append(r.interval_days)
        t = r.next_review_at + timedelta(hours=12)
    assert intervals == [14, 30, 60] and r.mastered
    # One scheduled item per question, reused each time.
    assert len(db.scalars(select(m.ReviewItem).where(m.ReviewItem.item_type == "lld")).all()) == 1


def test_lld_in_due_reviews_alongside_problems(db):
    svc.finish_session(db, session(db, "arr-easy-1", passed=False), "gave_up", now=T0)
    sid, _ = lld(db)
    svc.finish_lld_session(db, sid, "gave_up", now=T0 + timedelta(minutes=5))
    due = svc.due_reviews(db, now=T0 + timedelta(days=2))
    # Both originals are due tomorrow; the weak-concept variant (arr-easy-2) the day after.
    assert [(d["item_type"], d["slug"]) for d in due] == [
        ("problem", "arr-easy-1"), ("lld", "parking-lot"), ("problem", "arr-easy-2")]
    assert [d["due_day"] for d in due] == sorted(d["due_day"] for d in due)


def test_lld_ids_never_collide_with_problem_ids(db):
    """An LLD question with the same numeric id as a problem must not affect that problem."""
    target = pid(db, "arr-easy-1")
    q = m.LldQuestion(id=target, slug="elevator", title="Elevator", difficulty="medium", prompt_md="",
                      stages={}, rubric={}, new_requirement_md="", reference_design_md="", content_hash="y")
    db.add(q)
    db.commit()
    sid, _ = lld(db, qid=target)
    svc.finish_lld_session(db, sid, "gave_up", now=T0)
    # The problem with that id is still recommended and has no problem review item.
    assert svc.recommend(db, now=T0)["slug"] == "arr-easy-1"
    assert item(db, "arr-easy-1") is None
    assert [d["item_type"] for d in svc.due_reviews(db, now=T0 + timedelta(days=1))] == ["lld"]


# ------------------------------------------------------------------ query budget



def test_finish_session_query_budget(db):
    # A give-up on a two-concept problem after an earlier session: scores both concepts,
    # finds the primary weak and schedules a variant (every branch of finish_session).
    svc.finish_session(db, session(db, "arr-easy-1"), "gave_up", now=T0)
    ws = session(db, "win-medium", started=T0 + timedelta(days=1))
    with QueryCounter(db) as q:
        result = svc.finish_session(db, ws, "gave_up", now=T0 + timedelta(days=1))
    assert result.variant_problem_slug is not None and len(result.concepts) == 2
    # 11 writes + 12 single-purpose reads. Was 30 before concept stats / recent struggles were
    # batched (window functions) and repeated review-item lookups were removed.
    assert q.n <= 23, f"finish_session ran {q.n} queries"


def test_dashboard_query_budget(db):
    # Some history to summarise: two finished sessions (one scheduled a variant) and one open.
    svc.finish_session(db, session(db, "arr-easy-1"), "gave_up", now=T0)
    svc.finish_session(db, session(db, "win-medium", started=T0 + timedelta(days=1)), "solved",
                       now=T0 + timedelta(days=1))
    session(db, "arr-easy-1", started=T0 + timedelta(days=2))
    with QueryCounter(db) as q:
        d = stats.dashboard(db, now=T0 + timedelta(days=2))
    assert d["sessions_total"] == 3 and d["up_next"]
    # 26 today, and fixed however many problems or sessions exist: no per-card or per-concept
    # lookups (the cards, solved counts and recent struggles are each one query).
    assert q.n <= 26, f"dashboard ran {q.n} queries"
