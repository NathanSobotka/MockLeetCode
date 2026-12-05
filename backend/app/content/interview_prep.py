"""The Interview Prep list: content/interview_prep.yaml, validated.

The list is study-guide data (which questions are commonly reported, and where), not problem
content, so it isn't copied into the database: the API reads the file and joins it with your
progress on every request. Parsing is cached per file modification time, so an edit to the
YAML shows up on the next page load without restarting the server.
"""
from __future__ import annotations

from collections import Counter
from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

FILE_NAME = "interview_prep.yaml"


class PrepEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    slug: str
    # Most frequent first: companies[0] is shown as "asked most at".
    companies: list[str] = Field(min_length=1)
    # The name the question is known by in interviews, when this app's title differs.
    classic: str | None = None


class PrepFile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    companies: dict[str, str]  # key -> display name
    problems: list[PrepEntry]

    @model_validator(mode="after")
    def _check(self) -> PrepFile:
        unknown = sorted({c for e in self.problems for c in e.companies} - set(self.companies))
        if unknown:
            raise ValueError(f"companies not listed under `companies`: {unknown}")
        dups = [s for s, n in Counter(e.slug for e in self.problems).items() if n > 1]
        if dups:
            raise ValueError(f"listed twice: {dups}")
        return self


@lru_cache(maxsize=4)
def _parse(path: str, mtime: float) -> PrepFile:  # mtime is only the cache key
    return PrepFile.model_validate(yaml.safe_load(Path(path).read_text(encoding="utf-8")))


def load_prep(content_dir: Path) -> PrepFile:
    path = content_dir / FILE_NAME
    return _parse(str(path), path.stat().st_mtime)
