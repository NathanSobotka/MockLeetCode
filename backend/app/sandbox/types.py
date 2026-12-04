from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Verdict(str, Enum):
    PASSED = "passed"
    WRONG_ANSWER = "wrong_answer"
    RUNTIME_ERROR = "runtime_error"
    TIME_LIMIT_EXCEEDED = "time_limit_exceeded"
    MEMORY_LIMIT_EXCEEDED = "memory_limit_exceeded"
    INTERNAL_ERROR = "internal_error"


@dataclass
class Limits:
    per_test_ms: int = 2000
    memory_mb: int = 256
    max_processes: int = 64
    print_limit_bytes: int = 16 * 1024  # captured print() output per test
    stream_limit_bytes: int = 16 * 1024 * 1024  # whole protocol stream (return values included)
    startup_ms: int = 15000  # time allowed before the harness reports "ready"


@dataclass
class RunRequest:
    language: str
    code: str
    kind: str  # "function" | "class" | "sql"
    entry: str
    signature: dict
    inputs: list[dict]
    limits: Limits = field(default_factory=Limits)


@dataclass
class TestOutcome:
    """What the sandbox reported for one input. No judging here."""

    __test__ = False  # not a pytest class

    index: int
    status: str  # ok | error | memory | timeout | not_run
    value: Any = None
    stdout: str = ""
    error: str | None = None
    ms: float | None = None


@dataclass
class RunOutcome:
    """Raw result of one sandbox execution (one container / one process)."""

    tests: list[TestOutcome]
    load_error: str | None = None
    # Whole-run failure modes detected by the host:
    timed_out: bool = False  # watchdog killed the run; first not-finished test gets TLE
    oom_killed: bool = False
    crashed: str | None = None  # process died without finishing (non-zero exit, no OOM)
    output_overflow: bool = False
    internal_error: str | None = None
    wall_ms: float = 0.0
    mode: str = ""
