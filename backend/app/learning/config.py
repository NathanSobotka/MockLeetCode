"""Typed access to learning/config.yaml (validated at load time)."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

CONFIG_PATH = Path(__file__).with_name("config.yaml")


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class StruggleCfg(_Strict):
    help_points: dict[int, int]
    failed_submit_points: int
    failed_submit_cap: int
    target_minutes: dict[str, float]
    overtime_max_points: float
    overtime_full_at: float = Field(gt=1.0)
    confidence_points: dict[int, int]
    gave_up_score: int
    max_score: int

    @field_validator("help_points")
    @classmethod
    def _levels(cls, v: dict[int, int]) -> dict[int, int]:
        if sorted(v) != [0, 1, 2, 3, 4, 5]:
            raise ValueError("help_points needs levels 0-5")
        return v

    @field_validator("target_minutes")
    @classmethod
    def _diffs(cls, v: dict[str, float]) -> dict[str, float]:
        if set(v) != {"easy", "medium", "hard"}:
            raise ValueError("target_minutes needs easy, medium and hard")
        return v


class Band(_Strict):
    min_score: int
    interval_days: int = Field(ge=1)


class ScheduleCfg(_Strict):
    bands: list[Band] = Field(min_length=1)
    clean_intervals_days: list[int] = Field(min_length=1)
    problem_mastered_streak: int = Field(ge=1)

    @model_validator(mode="after")
    def _sorted(self) -> "ScheduleCfg":
        mins = [b.min_score for b in self.bands]
        if mins != sorted(mins, reverse=True):
            raise ValueError("schedule bands must be ordered from highest min_score to lowest")
        return self

    @property
    def clean_below(self) -> int:
        """Scores strictly below this are clean solves."""
        return self.bands[-1].min_score


class ConceptsCfg(_Strict):
    recent_attempts: int = Field(ge=1)
    recency_decay: float = Field(gt=0, le=1)
    weak_below: float
    weak_min_attempts: int = Field(ge=1)
    mastery_clean_days: int = Field(ge=1)
    mastery_revocable: bool


class VariantsCfg(_Strict):
    offset_days: int = Field(ge=0)
    max_open_per_concept: int = Field(ge=0)


class RecommendCfg(_Strict):
    step_up_after_clean: int = Field(ge=1)


class LldCfg(_Strict):
    target_minutes: float = Field(gt=0)
    rubric_weight: float = Field(ge=0, le=100)
    rubric_max_points: int = Field(ge=1)
    rubric_categories: list[str] = Field(min_length=1)

    @field_validator("rubric_categories")
    @classmethod
    def _unique(cls, v: list[str]) -> list[str]:
        if len(set(v)) != len(v):
            raise ValueError("rubric_categories must be unique")
        return v


class LearningConfig(_Strict):
    struggle: StruggleCfg
    schedule: ScheduleCfg
    concepts: ConceptsCfg
    variants: VariantsCfg
    recommend: RecommendCfg
    lld: LldCfg


def load_config(path: Path = CONFIG_PATH) -> LearningConfig:
    return LearningConfig.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


@lru_cache
def get_config() -> LearningConfig:
    return load_config()
