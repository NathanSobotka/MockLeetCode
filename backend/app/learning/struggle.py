"""Struggle score (0-100): how hard an attempt was. Higher = review sooner."""
from __future__ import annotations

from dataclasses import dataclass

from app.learning.config import LearningConfig


@dataclass(frozen=True)
class Attempt:
    difficulty: str  # easy | medium | hard
    max_help_level: int = 0  # 0-5
    failed_submissions: int = 0
    active_seconds: float = 0
    confidence: int | None = None  # 0 confident, 1 unsure, 2 not confident, None = not rated
    gave_up: bool = False


@dataclass(frozen=True)
class Breakdown:
    """Each component, so the UI can explain the score."""

    total: int
    help: float = 0
    failed: float = 0
    overtime: float = 0
    confidence: float = 0
    rubric: float = 0
    gave_up: bool = False


def overtime_points(active_seconds: float, target_minutes: float, max_points: float, full_at: float) -> float:
    """0 up to the target, then linear, reaching max_points at full_at x target."""
    if target_minutes <= 0:
        return 0.0
    minutes = max(active_seconds, 0) / 60.0
    over = (minutes - target_minutes) / (target_minutes * (full_at - 1.0))
    return max_points * min(max(over, 0.0), 1.0)


def _help(level: int, cfg: LearningConfig) -> float:
    return cfg.struggle.help_points[min(max(int(level), 0), 5)]


def _confidence(rating: int | None, cfg: LearningConfig) -> float:
    if rating is None:
        return 0.0
    return cfg.struggle.confidence_points[min(max(int(rating), 0), 2)]


def struggle_breakdown(a: Attempt, cfg: LearningConfig) -> Breakdown:
    s = cfg.struggle
    if a.gave_up:
        return Breakdown(total=s.gave_up_score, gave_up=True)
    help_pts = _help(a.max_help_level, cfg)
    failed = min(s.failed_submit_points * max(a.failed_submissions, 0), s.failed_submit_cap)
    overtime = overtime_points(a.active_seconds, s.target_minutes[a.difficulty], s.overtime_max_points, s.overtime_full_at)
    conf = _confidence(a.confidence, cfg)
    total = min(round(help_pts + failed + overtime + conf), s.max_score)
    return Breakdown(total=total, help=help_pts, failed=failed, overtime=round(overtime, 2), confidence=conf)


def struggle_score(a: Attempt, cfg: LearningConfig) -> int:
    return struggle_breakdown(a, cfg).total


def rubric_percent(scores: dict[str, float], cfg: LearningConfig) -> float:
    """Share of rubric points earned, 0.0-1.0.

    Only the configured categories count; each is clamped to 0..max; a missing
    category scores 0 (an incomplete grading must never look better)."""
    l = cfg.lld
    total = 0.0
    for cat in l.rubric_categories:
        v = scores.get(cat, 0)
        try:
            v = float(v)
        except (TypeError, ValueError):
            v = 0.0
        total += min(max(v, 0.0), l.rubric_max_points)
    return total / (l.rubric_max_points * len(l.rubric_categories))


@dataclass(frozen=True)
class LldAttempt:
    rubric_pct: float  # 0.0-1.0, share of rubric points earned
    max_help_level: int = 0
    active_seconds: float = 0
    confidence: int | None = None
    gave_up: bool = False


def lld_struggle_breakdown(a: LldAttempt, cfg: LearningConfig) -> Breakdown:
    s, l = cfg.struggle, cfg.lld
    if a.gave_up:
        return Breakdown(total=s.gave_up_score, gave_up=True)
    help_pts = _help(a.max_help_level, cfg)
    pct = min(max(a.rubric_pct, 0.0), 1.0)
    rubric = l.rubric_weight * (1.0 - pct)
    overtime = overtime_points(a.active_seconds, l.target_minutes, s.overtime_max_points, s.overtime_full_at)
    conf = _confidence(a.confidence, cfg)
    total = min(round(help_pts + rubric + overtime + conf), s.max_score)
    return Breakdown(total=total, help=help_pts, overtime=round(overtime, 2), confidence=conf, rubric=round(rubric, 2))


def lld_struggle_score(a: LldAttempt, cfg: LearningConfig) -> int:
    return lld_struggle_breakdown(a, cfg).total
