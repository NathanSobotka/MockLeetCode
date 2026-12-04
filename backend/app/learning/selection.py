"""Choosing problems: variants for weak concepts, and the recommended next problem."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from app.learning.config import LearningConfig

DIFF_RANK = {"easy": 0, "medium": 1, "hard": 2}
DIFFS = ("easy", "medium", "hard")


# ------------------------------------------------------------------ variants


@dataclass(frozen=True)
class Candidate:
    problem_id: int
    difficulty: str
    primary_concept_id: int
    solved: bool = False
    last_seen_at: datetime | None = None  # last finished or started session


def choose_variant(origin_id: int, origin_difficulty: str, concept_id: int,
                   candidates: list[Candidate], exclude: set[int] | None = None) -> int | None:
    """A different problem with the same primary concept and equal or lower
    difficulty. Preference: unsolved before solved; never seen before seen;
    longest-ago seen first; closest difficulty to the original; lowest id."""
    exclude = exclude or set()
    limit = DIFF_RANK[origin_difficulty]
    pool = [
        c for c in candidates
        if c.problem_id != origin_id
        and c.problem_id not in exclude
        and c.primary_concept_id == concept_id
        and DIFF_RANK[c.difficulty] <= limit
    ]
    if not pool:
        return None

    def key(c: Candidate):
        seen_ts = c.last_seen_at.timestamp() if c.last_seen_at else float("-inf")
        return (c.solved, c.last_seen_at is not None, seen_ts, limit - DIFF_RANK[c.difficulty], c.problem_id)

    return min(pool, key=key).problem_id


# ------------------------------------------------------------------ recommendation


@dataclass(frozen=True)
class ConceptView:
    concept_id: int
    roadmap_order: int
    prereq_ids: tuple[int, ...] = ()
    score: float | None = None
    attempts: int = 0
    mastered: bool = False


@dataclass(frozen=True)
class ProblemView:
    problem_id: int
    difficulty: str
    primary_concept_id: int
    status: str = "new"  # new | attempted | solved | mastered
    clean_solves: int = 0  # finished sessions with a clean score


@dataclass
class Recommendation:
    problem_id: int
    concept_id: int
    difficulty: str
    reason: str
    considered: list[int] = field(default_factory=list)


def target_difficulty(problems_in_concept: list[ProblemView], cfg: LearningConfig) -> str:
    """Step up a difficulty after enough clean solves at the current one."""
    need = cfg.recommend.step_up_after_clean
    clean_by = {d: 0 for d in DIFFS}
    for p in problems_in_concept:
        clean_by[p.difficulty] += p.clean_solves
    if clean_by["easy"] < need:
        return "easy"
    if clean_by["medium"] < need:
        return "medium"
    return "hard"


def _pick_in_concept(problems: list[ProblemView], target: str, excluded: set[int]) -> ProblemView | None:
    open_ = [p for p in problems if p.problem_id not in excluded and p.status in ("new", "attempted")]
    if not open_:
        return None
    t = DIFF_RANK[target]
    # Nearest difficulty to the target (ties: the easier one), new before attempted, then id.
    return min(open_, key=lambda p: (abs(DIFF_RANK[p.difficulty] - t), DIFF_RANK[p.difficulty],
                                     p.status != "new", p.problem_id))


def recommend_next(concepts: list[ConceptView], problems: list[ProblemView], cfg: LearningConfig,
                   excluded: set[int] | None = None) -> Recommendation | None:
    """The next new problem to learn from (reviews due are listed separately).

    Concepts eligible: not mastered, and either already attempted or every
    prerequisite satisfied (practiced, or has no problems at all). Order:
    practiced concepts weakest first, then untouched concepts in roadmap order.
    `excluded` should hold problems already in the review queue.
    """
    excluded = excluded or set()
    by_id = {c.concept_id: c for c in concepts}
    has_problems = {p.primary_concept_id for p in problems}
    practiced = {c.concept_id for c in concepts if c.attempts > 0 or c.mastered}
    # A prerequisite is satisfied once practiced, or if it has no problems to practice.
    satisfied = practiced | {cid for cid in by_id if cid not in has_problems}
    eligible = [
        c for c in concepts
        if not c.mastered
        and (c.attempts > 0 or all(p in satisfied for p in c.prereq_ids if p in by_id))
    ]
    eligible.sort(key=lambda c: (
        c.attempts == 0,
        c.score if c.score is not None else 0.0,
        c.roadmap_order,
    ))
    problems_by_concept: dict[int, list[ProblemView]] = {}
    for p in problems:
        problems_by_concept.setdefault(p.primary_concept_id, []).append(p)

    considered: list[int] = []
    for c in eligible:
        considered.append(c.concept_id)
        pool = problems_by_concept.get(c.concept_id, [])
        target = target_difficulty(pool, cfg)
        pick = _pick_in_concept(pool, target, excluded)
        if pick is None:
            continue
        if c.attempts == 0:
            reason = "next concept on your roadmap"
        elif c.score is not None and c.score < cfg.concepts.weak_below:
            reason = f"weakest concept (score {c.score:.0f})"
        else:
            reason = "keep building toward mastery"
        if pick.difficulty != target:
            reason += f"; no open {target} problems, so {pick.difficulty}"
        return Recommendation(pick.problem_id, c.concept_id, pick.difficulty, reason, considered)
    return None
