"""Spaced-repetition scheduling from a struggle score.

Due dates are whole local calendar days: an item reviewed on Monday with a
1-day interval is due from the start of Tuesday in the user's timezone.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from app.learning.config import LearningConfig


@dataclass(frozen=True)
class ScheduleResult:
    interval_days: int
    clean_streak: int
    is_clean: bool
    due_at: datetime  # UTC
    due_day: date  # local calendar day


def is_clean(score: int, cfg: LearningConfig, gave_up: bool = False) -> bool:
    return not gave_up and score < cfg.schedule.clean_below


def local_day(moment: datetime, tz: ZoneInfo) -> date:
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(tz).date()


def start_of_local_day(day: date, tz: ZoneInfo) -> datetime:
    """UTC instant when `day` begins in `tz`."""
    return datetime.combine(day, time.min, tzinfo=tz).astimezone(timezone.utc)


def interval_for(score: int, prev_clean_streak: int, cfg: LearningConfig, gave_up: bool = False) -> tuple[int, int, bool]:
    """Returns (interval_days, new_clean_streak, is_clean)."""
    sch = cfg.schedule
    if gave_up:
        score = max(score, cfg.struggle.gave_up_score)  # giving up always schedules like 100
    if not is_clean(score, cfg, gave_up):
        for band in sch.bands:
            if score >= band.min_score:
                return band.interval_days, 0, False
        raise AssertionError("unreachable: score below lowest band is clean")
    streak = max(prev_clean_streak, 0) + 1
    steps = sch.clean_intervals_days
    return steps[min(streak, len(steps)) - 1], streak, True


def next_review(score: int, prev_clean_streak: int, reviewed_at: datetime, tz: ZoneInfo,
                cfg: LearningConfig, gave_up: bool = False) -> ScheduleResult:
    days, streak, clean = interval_for(score, prev_clean_streak, cfg, gave_up)
    due_day = local_day(reviewed_at, tz) + timedelta(days=days)
    return ScheduleResult(days, streak, clean, start_of_local_day(due_day, tz), due_day)


def end_of_today(now: datetime, tz: ZoneInfo) -> datetime:
    """UTC instant when the user's local 'today' ends: items due before this are due today."""
    return start_of_local_day(local_day(now, tz) + timedelta(days=1), tz)
