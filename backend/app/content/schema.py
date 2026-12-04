"""Pydantic models for content files (content/concepts.yaml, content/problems/*.yaml)."""
from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
# dict = a JSON object (string keys), passed to the code as a plain Python dict.
TYPE_RE = re.compile(r"^(int|float|bool|str|dict|ListNode|TreeNode|any|(list|List|dict|Dict)\[.+\])$")


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ------------------------------------------------------------------ concepts


class ConceptSpec(_Strict):
    slug: str
    name: str
    tier: Literal["foundation", "core", "advanced"]
    order: int
    prereqs: list[str] = []
    description: str = ""
    # Phases 9-11: which practice track the concept belongs to, and its lesson file
    # (content/lessons/<file>, markdown) shown on the Learn page.
    track: Literal["algorithms", "debugging", "refactoring", "patterns", "databases"] = "algorithms"
    lesson: str | None = None


class ConceptsFile(_Strict):
    concepts: list[ConceptSpec]

    @model_validator(mode="after")
    def _check(self) -> "ConceptsFile":
        order_of = {}
        for c in self.concepts:
            if c.slug in order_of:
                raise ValueError(f"duplicate concept {c.slug}")
            order_of[c.slug] = c.order
        for c in self.concepts:
            for p in c.prereqs:
                if p not in order_of:
                    raise ValueError(f"{c.slug}: unknown prereq {p}")
                if order_of[p] >= c.order:
                    raise ValueError(f"{c.slug}: prereq {p} must come earlier in the roadmap")
        return self


# ------------------------------------------------------------------ problems


class Param(_Strict):
    name: str
    type: str

    @field_validator("type")
    @classmethod
    def _type(cls, v: str) -> str:
        if not TYPE_RE.match(v.replace(" ", "")):
            raise ValueError(f"unsupported type {v!r}")
        return v


class Signature(_Strict):
    function: str | None = None  # kind=function: entry function / Solution method
    class_name: str | None = None  # kind=class: class under test
    params: list[Param] = []
    returns: str = "any"
    mutates: str | None = None  # in-place problems: name of the param to read back
    # kind=sql: the database schema. Table name -> column definitions in SQLite syntax,
    # e.g. {"Employees": ["id INTEGER PRIMARY KEY", "name TEXT", "salary INTEGER"]}.
    # Each test input then maps every table name to its rows (lists in column order).
    tables: dict[str, list[str]] | None = None


class LeetCodeRef(_Strict):
    number: int
    url: str


class Example(_Strict):
    input: dict[str, Any]
    output: Any
    explanation: str | None = None


class TestSpec(_Strict):
    input: dict[str, Any]
    expected: Any


class Tests(_Strict):
    visible: list[TestSpec] = Field(min_length=1)
    hidden: list[TestSpec] = []


class Complexity(_Strict):
    time: str
    space: str


class BugSpec(_Strict):
    """Debug mode: where the planted bug is (1-based lines of starter_code) and what it is.
    Never sent to the browser; used for hints, the walkthrough and the "lines changed" score."""

    lines: list[int] = Field(min_length=1)
    summary: str


class ProblemSpec(_Strict):
    slug: str
    title: str
    difficulty: Literal["easy", "medium", "hard"]
    source: Literal["original", "classic"] = "original"
    leetcode: LeetCodeRef | None = None
    lists: list[str] = []
    concepts: list[str] = Field(min_length=1)  # first is primary
    kind: Literal["function", "class", "sql"] = "function"
    description: str
    examples: list[Example] = Field(min_length=1)
    constraints: list[str] = []
    signature: Signature
    comparator: str | dict = "exact"
    starter_code: dict[str, str]
    reference_solution: dict[str, str]
    brute_force: dict[str, str] | None = None
    generator: str | None = None  # python: def generate(rng, size) -> input dict
    generated_tests: int = 20
    cross_check_trials: int = 500
    complexity: Complexity
    hints: dict[int, str]
    tests: Tests
    time_limit_ms: int = 2000
    # Practice mode (Phases 9-11). solve = write it from the starter; debug = starter is a
    # buggy program to fix; refactor = starter is working but messy code to clean up;
    # pattern = implement it with a named design pattern.
    mode: Literal["solve", "debug", "refactor", "pattern", "sql"] = "solve"
    bug: BugSpec | None = None                 # debug
    refactor_goals: list[str] = []             # refactor: what a good refactor achieves
    pattern: str | None = None                 # pattern: e.g. "observer"
    # pattern (optional): trusted author code run on the HOST against the parsed source
    # (ast only, never executed): def check(tree, source) -> list[str] of problems found.
    structure_check: str | None = None

    @field_validator("slug")
    @classmethod
    def _slug(cls, v: str) -> str:
        if not SLUG_RE.match(v):
            raise ValueError("slug must be lowercase words joined by hyphens")
        return v

    @field_validator("hints")
    @classmethod
    def _hints(cls, v: dict[int, str]) -> dict[int, str]:
        if sorted(v) != [1, 2, 3, 4]:
            raise ValueError("hints must have exactly levels 1, 2, 3 and 4")
        return v

    @model_validator(mode="after")
    def _check(self) -> "ProblemSpec":
        if self.kind == "function" and not self.signature.function:
            raise ValueError("kind=function needs signature.function")
        if self.kind == "class" and not self.signature.class_name:
            raise ValueError("kind=class needs signature.class_name")
        if (self.kind == "sql") != (self.mode == "sql"):
            raise ValueError("kind=sql and mode=sql go together (a database problem)")
        if self.kind == "sql":
            if not self.signature.tables or self.signature.params:
                raise ValueError("kind=sql needs signature.tables (and no params)")
            for where, items in (
                ("examples", [e.input for e in self.examples]),
                ("tests.visible", [t.input for t in self.tests.visible]),
                ("tests.hidden", [t.input for t in self.tests.hidden]),
            ):
                for i, inp in enumerate(items):
                    if set(inp) != set(self.signature.tables):
                        raise ValueError(f"{where}[{i}] tables {sorted(inp)} != schema {sorted(self.signature.tables)}")
                    for t, rows in inp.items():
                        width = len(self.signature.tables[t])
                        if not isinstance(rows, list) or any(not isinstance(r, list) or len(r) != width for r in rows):
                            raise ValueError(f"{where}[{i}].{t}: every row must be a list of {width} values")
        lang = self.language
        if lang not in self.starter_code or lang not in self.reference_solution:
            raise ValueError(f"starter_code and reference_solution need a {lang} entry")
        if self.source == "classic" and self.leetcode is None:
            raise ValueError("classic problems need a leetcode reference")
        names = [p.name for p in self.signature.params]
        if self.signature.mutates and self.signature.mutates not in names:
            raise ValueError("signature.mutates must name a param")
        if self.kind == "function":
            expected_keys = set(names)
            for where, items in (
                ("examples", [e.input for e in self.examples]),
                ("tests.visible", [t.input for t in self.tests.visible]),
                ("tests.hidden", [t.input for t in self.tests.hidden]),
            ):
                for i, inp in enumerate(items):
                    if set(inp) != expected_keys:
                        raise ValueError(
                            f"{where}[{i}] keys {sorted(inp)} don't match params {sorted(expected_keys)}"
                        )
        self.comparator_spec()  # raises if malformed
        if (self.mode == "debug") != (self.bug is not None):
            raise ValueError("mode=debug needs a `bug` block (and only debug problems have one)")
        if self.bug and max(self.bug.lines) > len(self.starter_code[self.language].splitlines()):
            raise ValueError("bug.lines points past the end of starter_code")
        if self.mode == "refactor" and not self.refactor_goals:
            raise ValueError("mode=refactor needs refactor_goals")
        if self.mode != "refactor" and self.refactor_goals:
            raise ValueError("refactor_goals is only for mode=refactor")
        if (self.mode == "pattern") != bool(self.pattern):
            raise ValueError("mode=pattern needs `pattern` (and only pattern problems have one)")
        if self.structure_check and "def check" not in self.structure_check:
            raise ValueError("structure_check must define check(tree, source)")
        return self

    @property
    def language(self) -> str:
        """The language the starter, reference and student code are written in."""
        return "sql" if self.kind == "sql" else "python"

    @property
    def entry(self) -> str:
        return (self.signature.function if self.kind == "function" else self.signature.class_name) or ""

    def comparator_spec(self) -> dict:
        c = self.comparator
        if isinstance(c, dict):
            if c.get("type") not in {"exact", "unordered", "unordered_nested", "float", "checker"}:
                raise ValueError(f"bad comparator {c!r}")
            if c["type"] == "checker" and "def check" not in str(c.get("code", "")):
                raise ValueError("checker comparator needs code defining check(input, expected, actual)")
            return c
        if c in ("exact", "unordered", "unordered_nested"):
            return {"type": c}
        if c.startswith("float"):
            tol = float(c.split(":", 1)[1]) if ":" in c else 1e-6
            return {"type": "float", "tol": tol}
        raise ValueError(f"bad comparator {c!r}")

    def signature_dict(self) -> dict:
        return self.signature.model_dump(exclude_none=True)
