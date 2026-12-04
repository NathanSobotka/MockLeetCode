"""Per-concept score (recent attempts weigh more) and mastery tracking."""
from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date

from app.learning.config import LearningConfig


def concept_score(struggles_newest_first: list[int], cfg: LearningConfig) -> float | None:
    """Weighted average of (100 - struggle); weight decays with each older attempt.
    None when there are no attempts yet."""
    c = cfg.concepts
    recent = struggles_newest_first[: c.recent_attempts]
    if not recent:
        return None
    weights = [c.recency_decay**k for k in range(len(recent))]
    total = sum(w * (100 - s) for w, s in zip(weights, recent))
    return round(total / sum(weights), 2)


def is_weak(score: float | None, attempts: int, cfg: LearningConfig) -> bool:
    return score is not None and attempts >= cfg.concepts.weak_min_attempts and score < cfg.concepts.weak_below


@dataclass(frozen=True)
class MasteryState:
    clean_day_streak: int = 0
    last_clean_day: date | None = None
    mastered: bool = False


@dataclass(frozen=True)
class MasteryUpdate:
    state: MasteryState
    became_mastered: bool = False
    lost_mastery: bool = False


def update_mastery(state: MasteryState, clean: bool, day: date, cfg: LearningConfig) -> MasteryUpdate:
    """Apply one finished attempt on a problem tagged with this concept.

    * clean on a new local day   -> streak + 1
    * clean again on the same day -> no change (doesn't count, doesn't reset)
    * not clean                   -> streak resets to 0 (and mastery is lost if revocable)
    """
    c = cfg.concepts
    if not clean:
        lost = state.mastered and c.mastery_revocable
        new = MasteryState(0, state.last_clean_day, state.mastered and not c.mastery_revocable)
        return MasteryUpdate(new, lost_mastery=lost)
    if state.last_clean_day == day:
        return MasteryUpdate(state)
    streak = state.clean_day_streak + 1
    mastered = state.mastered or streak >= c.mastery_clean_days
    new = replace(state, clean_day_streak=streak, last_clean_day=day, mastered=mastered)
    return MasteryUpdate(new, became_mastered=mastered and not state.mastered)
