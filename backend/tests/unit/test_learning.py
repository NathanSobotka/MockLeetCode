"""Unit tests for the learning algorithm (pure functions, default config)."""
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from app.learning.concepts import MasteryState, concept_score, is_weak, update_mastery
from app.learning.config import get_config, load_config
from app.learning.schedule import end_of_today, interval_for, is_clean, next_review
from app.learning.selection import (
    Candidate,
    ConceptView,
    ProblemView,
    choose_variant,
    recommend_next,
    target_difficulty,
)
from app.learning.struggle import (
    Attempt,
    LldAttempt,
    lld_struggle_score,
    overtime_points,
    struggle_breakdown,
    struggle_score,
)

CFG = get_config()
UTC = timezone.utc
NY = ZoneInfo("America/New_York")


def score(**kw) -> int:
    kw.setdefault("difficulty", "easy")
    return struggle_score(Attempt(**kw), CFG)


# ------------------------------------------------------------------ config


def test_config_file_loads_and_matches_spec():
    cfg = load_config()
    assert cfg.struggle.help_points == {0: 0, 1: 10, 2: 20, 3: 35, 4: 50, 5: 70}
    assert cfg.struggle.target_minutes == {"easy": 20, "medium": 35, "hard": 50}
    assert [b.interval_days for b in cfg.schedule.bands] == [1, 3, 7]
    assert cfg.schedule.clean_intervals_days == [14, 30, 60]
    assert cfg.schedule.clean_below == 25


# ------------------------------------------------------------------ struggle score


@pytest.mark.parametrize("level,points", [(0, 0), (1, 10), (2, 20), (3, 35), (4, 50), (5, 70)])
def test_each_help_level(level, points):
    assert score(max_help_level=level) == points


@pytest.mark.parametrize("fails,points", [(0, 0), (1, 5), (3, 15), (4, 20), (5, 20), (50, 20)])
def test_failed_submissions_capped_at_20(fails, points):
    assert score(failed_submissions=fails) == points


@pytest.mark.parametrize(
    "difficulty,minutes,points",
    [
        ("easy", 10, 0),       # well under
        ("easy", 19.9, 0),     # just under
        ("easy", 20, 0),       # exactly at target
        ("easy", 30, 8),       # 1.5x -> half of 15 = 7.5, rounds to 8
        ("easy", 40, 15),      # 2x -> full 15
        ("easy", 200, 15),     # capped
        ("medium", 35, 0),
        ("medium", 70, 15),
        ("hard", 50, 0),
        ("hard", 75, 8),
        ("hard", 100, 15),
    ],
)
def test_time_penalty_edges(difficulty, minutes, points):
    assert score(difficulty=difficulty, active_seconds=minutes * 60) == points


def test_overtime_is_linear():
    assert overtime_points(25 * 60, 20, 15, 2.0) == pytest.approx(3.75)


@pytest.mark.parametrize("rating,points", [(None, 0), (0, 0), (1, 5), (2, 15)])
def test_confidence_points(rating, points):
    assert score(confidence=rating) == points


def test_components_add_up():
    b = struggle_breakdown(Attempt("medium", max_help_level=2, failed_submissions=2,
                                   active_seconds=70 * 60, confidence=1), CFG)
    assert (b.help, b.failed, b.overtime, b.confidence) == (20, 10, 15, 5)
    assert b.total == 50


def test_give_up_is_100_regardless():
    assert score(gave_up=True) == 100
    assert score(gave_up=True, max_help_level=0, confidence=0) == 100


def test_total_capped_at_100():
    # 70 + 20 + 15 + 15 = 120 -> 100
    assert score(max_help_level=5, failed_submissions=10, active_seconds=10_000, confidence=2) == 100


def test_clean_solve_example():
    assert score(failed_submissions=1, confidence=1) == 10


# ------------------------------------------------------------------ schedule bands


@pytest.mark.parametrize(
    "s,days,clean",
    [(100, 1, False), (75, 1, False), (74, 3, False), (50, 3, False),
     (49, 7, False), (25, 7, False), (24, 14, True), (0, 14, True)],
)
def test_schedule_band_boundaries(s, days, clean):
    interval, streak, is_c = interval_for(s, 0, CFG)
    assert (interval, is_c) == (days, clean)
    assert streak == (1 if clean else 0)


def test_clean_progression_14_30_60_then_60():
    streak = 0
    seen = []
    for _ in range(5):
        days, streak, _ = interval_for(10, streak, CFG)
        seen.append(days)
    assert seen == [14, 30, 60, 60, 60]
    assert streak == 5


def test_non_clean_resets_progression():
    _, streak, _ = interval_for(10, 0, CFG)
    _, streak, _ = interval_for(10, streak, CFG)  # 30 days, streak 2
    days, streak, _ = interval_for(40, streak, CFG)
    assert (days, streak) == (7, 0)
    days, streak, _ = interval_for(5, streak, CFG)
    assert (days, streak) == (14, 1)  # starts again at 14


def test_give_up_is_never_clean():
    assert not is_clean(0, CFG, gave_up=True)
    days, streak, clean = interval_for(0, 2, CFG, gave_up=True)
    assert (days, streak, clean) == (1, 0, False)


def test_due_dates_use_local_calendar_days():
    # 23:30 on Mar 3 in New York is already Mar 4 in UTC.
    reviewed = datetime(2026, 3, 4, 4, 30, tzinfo=UTC)
    r = next_review(80, 0, reviewed, NY, CFG)
    assert r.due_day == date(2026, 3, 4)  # local Mar 3 + 1 day
    assert r.due_at == datetime(2026, 3, 4, 5, 0, tzinfo=UTC)  # local midnight (EST = UTC-5)


def test_end_of_today():
    now = datetime(2026, 7, 1, 15, 0, tzinfo=UTC)  # 11:00 in New York (EDT)
    assert end_of_today(now, NY) == datetime(2026, 7, 2, 4, 0, tzinfo=UTC)


# ------------------------------------------------------------------ concept score


def test_concept_score_none_without_attempts():
    assert concept_score([], CFG) is None


def test_concept_score_weights_recent_attempts_more():
    # Newest attempt was bad (80), older ones were good (0).
    recent_bad = concept_score([80, 0, 0], CFG)
    # Same attempts, but the bad one is the oldest.
    old_bad = concept_score([0, 0, 80], CFG)
    assert recent_bad < old_bad
    # Exact value: weights 1, .7, .49 -> (20*1 + 100*.7 + 100*.49) / 2.19
    assert recent_bad == pytest.approx(round((20 + 70 + 49) / 2.19, 2))


def test_concept_score_uses_only_recent_window():
    old = [0] * 10
    assert concept_score([100] + old, CFG) == concept_score([100] + old + [100, 100, 100], CFG)


def test_weak_threshold():
    assert is_weak(59.9, 1, CFG)
    assert not is_weak(60, 1, CFG)
    assert not is_weak(None, 0, CFG)


# ------------------------------------------------------------------ mastery


D1, D2, D3 = date(2026, 1, 1), date(2026, 1, 2), date(2026, 1, 3)


def apply(events):
    st = MasteryState()
    updates = []
    for clean, day in events:
        u = update_mastery(st, clean, day, CFG)
        st = u.state
        updates.append(u)
    return st, updates


def test_three_clean_solves_on_different_days_masters():
    st, ups = apply([(True, D1), (True, D2), (True, D3)])
    assert st.mastered and st.clean_day_streak == 3
    assert ups[-1].became_mastered and not ups[1].became_mastered


def test_same_day_clean_solves_count_once():
    st, _ = apply([(True, D1), (True, D1), (True, D1), (True, D2)])
    assert st.clean_day_streak == 2 and not st.mastered


def test_same_day_repeat_does_not_reset():
    st, _ = apply([(True, D1), (True, D2), (True, D2), (True, D3)])
    assert st.mastered


def test_non_clean_resets_streak():
    st, _ = apply([(True, D1), (True, D2), (False, D2), (True, D3)])
    assert st.clean_day_streak == 1 and not st.mastered


def test_mastery_lost_on_non_clean_when_revocable():
    st, ups = apply([(True, D1), (True, D2), (True, D3), (False, date(2026, 1, 9))])
    assert not st.mastered and ups[-1].lost_mastery


# ------------------------------------------------------------------ variants


T0 = datetime(2026, 1, 1, tzinfo=UTC)


def test_variant_prefers_unsolved_then_oldest_seen():
    cands = [
        Candidate(1, "medium", 7),  # origin
        Candidate(2, "easy", 7, solved=True, last_seen_at=T0),
        Candidate(3, "medium", 7, solved=False, last_seen_at=T0 + timedelta(days=5)),
        Candidate(4, "easy", 7, solved=False, last_seen_at=T0 + timedelta(days=1)),
    ]
    assert choose_variant(1, "medium", 7, cands) == 4  # unsolved, seen longest ago


def test_variant_prefers_never_seen():
    cands = [Candidate(2, "easy", 7, last_seen_at=T0), Candidate(3, "easy", 7)]
    assert choose_variant(1, "easy", 7, cands) == 3


def test_variant_respects_difficulty_and_concept():
    cands = [
        Candidate(2, "hard", 7),          # harder than origin: no
        Candidate(3, "easy", 8),          # other concept: no
        Candidate(4, "easy", 7, solved=True, last_seen_at=T0),
    ]
    assert choose_variant(1, "medium", 7, cands) == 4
    assert choose_variant(1, "medium", 7, cands, exclude={4}) is None


def test_variant_never_returns_origin():
    assert choose_variant(1, "easy", 7, [Candidate(1, "easy", 7)]) is None


# ------------------------------------------------------------------ recommendation


def concepts_chain():
    # arrays(1) -> two-pointers(2) -> sliding-window(3)
    return [
        ConceptView(1, 1),
        ConceptView(2, 2, prereq_ids=(1,)),
        ConceptView(3, 3, prereq_ids=(2,)),
    ]


def test_beginner_gets_first_roadmap_concept_easy():
    probs = [ProblemView(10, "medium", 1), ProblemView(11, "easy", 1), ProblemView(20, "easy", 2)]
    r = recommend_next(concepts_chain(), probs, CFG)
    assert r.problem_id == 11 and r.concept_id == 1


def test_locked_concepts_are_skipped():
    # arrays has a problem but it's already queued; two-pointers stays locked until arrays is practised.
    probs = [ProblemView(10, "easy", 1), ProblemView(20, "easy", 2)]
    assert recommend_next(concepts_chain(), probs, CFG, excluded={10}) is None


def test_weakest_practised_concept_first():
    cs = [
        ConceptView(1, 1, score=90, attempts=3),
        ConceptView(2, 2, prereq_ids=(1,), score=40, attempts=2),
        ConceptView(3, 3, prereq_ids=(2,)),
    ]
    probs = [ProblemView(10, "easy", 1), ProblemView(20, "easy", 2), ProblemView(30, "easy", 3)]
    r = recommend_next(cs, probs, CFG)
    assert r.concept_id == 2 and "weakest" in r.reason


def test_mastered_concepts_skipped():
    cs = [ConceptView(1, 1, mastered=True, attempts=3, score=95), ConceptView(2, 2, prereq_ids=(1,))]
    probs = [ProblemView(10, "easy", 1), ProblemView(20, "easy", 2)]
    assert recommend_next(cs, probs, CFG).concept_id == 2


def test_difficulty_steps_up_after_two_clean():
    pool = [ProblemView(1, "easy", 1, "solved", 1), ProblemView(2, "easy", 1, "solved", 1),
            ProblemView(3, "medium", 1), ProblemView(4, "easy", 1)]
    assert target_difficulty(pool, CFG) == "medium"
    r = recommend_next([ConceptView(1, 1, score=80, attempts=2)], pool, CFG)
    assert r.problem_id == 3


def test_falls_back_to_nearest_difficulty():
    pool = [ProblemView(1, "hard", 1)]
    r = recommend_next([ConceptView(1, 1)], pool, CFG)
    assert r.problem_id == 1 and "no open easy" in r.reason


def test_excluded_problems_not_recommended():
    pool = [ProblemView(1, "easy", 1), ProblemView(2, "easy", 1)]
    assert recommend_next([ConceptView(1, 1)], pool, CFG, excluded={1}).problem_id == 2


# ------------------------------------------------------------------ LLD


def test_lld_perfect_rubric_no_help_is_zero():
    assert lld_struggle_score(LldAttempt(rubric_pct=1.0), CFG) == 0


def test_lld_combines_help_rubric_and_confidence():
    # help level 2 = 20, rubric 60% -> 50 * 0.4 = 20, unsure = 5
    assert lld_struggle_score(LldAttempt(rubric_pct=0.6, max_help_level=2, confidence=1), CFG) == 45


def test_lld_overtime_and_cap_and_give_up():
    assert lld_struggle_score(LldAttempt(rubric_pct=1.0, active_seconds=90 * 60), CFG) == 15
    assert lld_struggle_score(LldAttempt(rubric_pct=0.0, max_help_level=5, confidence=2), CFG) == 100
    assert lld_struggle_score(LldAttempt(rubric_pct=1.0, gave_up=True), CFG) == 100


def test_prereq_without_problems_does_not_block():
    cs = [ConceptView(1, 1), ConceptView(2, 2, prereq_ids=(1,))]
    r = recommend_next(cs, [ProblemView(20, "easy", 2)], CFG)
    assert r is not None and r.concept_id == 2


def test_attempted_concept_is_always_eligible():
    cs = [ConceptView(1, 1), ConceptView(2, 2, prereq_ids=(1,), score=10, attempts=1)]
    probs = [ProblemView(10, "easy", 1), ProblemView(20, "easy", 2), ProblemView(21, "easy", 2)]
    r = recommend_next(cs, probs, CFG, excluded={20})
    assert r.problem_id == 21 and "weakest" in r.reason


# ------------------------------------------------------------------ LLD rubric


from app.learning.struggle import rubric_percent  # noqa: E402

ALL4 = {c: 4 for c in CFG.lld.rubric_categories}


def test_rubric_percent_full_and_partial():
    assert rubric_percent(ALL4, CFG) == 1.0
    half = {c: 2 for c in CFG.lld.rubric_categories}
    assert rubric_percent(half, CFG) == 0.5


def test_rubric_missing_category_counts_zero():
    scores = dict(ALL4)
    scores.pop("solid")
    assert rubric_percent(scores, CFG) == pytest.approx(16 / 20)


def test_rubric_ignores_unknown_and_clamps_bad_values():
    scores = {**ALL4, "bonus": 100, "requirements": 9, "solid": -3, "edge_cases": "oops"}
    # requirements clamps to 4, solid to 0, edge_cases invalid -> 0: 4+4+0+4+0 = 12
    assert rubric_percent(scores, CFG) == pytest.approx(12 / 20)


def test_rubric_feeds_lld_score():
    # 3/4 everywhere = 75% -> 50 * 0.25 = 12.5 -> rounds to 12 (banker's) or 13; just check band
    s = lld_struggle_score(LldAttempt(rubric_pct=rubric_percent({c: 3 for c in CFG.lld.rubric_categories}, CFG)), CFG)
    assert s in (12, 13) and interval_for(s, 0, CFG)[0] == 14


def test_lld_config_rejects_duplicate_categories():
    data = CFG.model_dump()
    data["lld"]["rubric_categories"] = ["solid", "solid"]
    from app.learning.config import LearningConfig
    with pytest.raises(Exception):
        LearningConfig.model_validate(data)
