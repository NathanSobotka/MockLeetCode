"""Authoring helper: fill in `expected:` for hand-written test inputs.

Writing hundreds of expected outputs by hand is where mistakes creep in, and a
wrong expected value would mark correct student code as wrong. So the author
writes only the test INPUTS (the edge cases are the thoughtful part), and this
tool computes each expected output by running the problem's **brute force**,
a deliberately simple, independent implementation. It also runs the
**reference** solution on the same inputs and refuses to write anything if the
two disagree (under the problem's comparator). The validator later checks the
reference against these values plus 500 random brute-force cross-checks.

Examples in the description are NOT filled: those are worked by hand, which is
a third, human check on both implementations.

The file is edited as text so its formatting (block literals, comments) stays
as written: after every `- input: ...` line in the tests section that has no
`expected:` line, it inserts `  expected: <json>` (JSON is valid YAML).

    python -m app.content fill [--only SLUG] [--mode local|docker]
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from app.content.schema import ProblemSpec
from app.content.validator import _describe_failure, _run, problem_files
from app.sandbox.checker import NO_EXPECTED, judge
from app.sandbox.types import Verdict

INPUT_LINE = re.compile(r"^(\s*)- input: ")


@dataclass
class FillResult:
    path: Path
    filled: int = 0
    errors: list[str] = field(default_factory=list)


def _missing_positions(lines: list[str]) -> list[int]:
    """Line indexes of `- input:` lines (inside `tests:`) not followed by `expected:`."""
    out = []
    in_tests = False
    for i, line in enumerate(lines):
        if re.match(r"^\S", line):  # a top-level key starts / ends a section
            in_tests = line.startswith("tests:")
            continue
        if in_tests and (m := INPUT_LINE.match(line)):
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            if not re.match(rf"^{m.group(1)}  expected:", nxt):
                out.append(i)
    return out


def fill_file(path: Path, mode: str | None = None) -> FillResult:
    res = FillResult(path=path)
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    missing = _missing_positions(lines)
    if not missing:
        return res

    data = yaml.safe_load(text)
    tests = data.get("tests") or {}
    todo = []  # (section, index) in file order
    for section in ("visible", "hidden"):
        for k, t in enumerate(tests.get(section) or []):
            if "expected" not in t:
                t["expected"] = None  # placeholder so the schema accepts it
                todo.append((section, k))
    if len(todo) != len(missing):
        res.errors.append(f"found {len(missing)} input lines without expected, but YAML has {len(todo)}: "
                          "write each test as a one-line `- input: {...}`")
        return res
    try:
        spec = ProblemSpec.model_validate(data)
    except Exception as exc:  # noqa: BLE001
        res.errors.append(f"schema: {exc}")
        return res
    if not spec.brute_force:
        res.errors.append("needs a brute_force solution to compute expected values independently")
        return res

    inputs = [tests[s][k]["input"] for s, k in todo]
    comparator = spec.comparator_spec()
    b_out = _run(spec, spec.brute_force["python"], inputs, per_test_ms=10_000, mode=mode)
    bj = judge(b_out, inputs, [NO_EXPECTED] * len(inputs), comparator, 10_000)
    if bj.verdict != Verdict.PASSED:
        res.errors.append(f"brute force failed: {_describe_failure(bj)}")
        return res
    truth = [c.actual for c in bj.cases]

    r_out = _run(spec, spec.reference_solution["python"], inputs, mode=mode)
    rj = judge(r_out, inputs, truth, comparator, spec.time_limit_ms)
    if rj.verdict != Verdict.PASSED:
        res.errors.append(f"reference disagrees with brute force: {_describe_failure(rj)}")
        return res

    for pos, value in sorted(zip(missing, truth), reverse=True):  # bottom-up keeps indexes valid
        indent = INPUT_LINE.match(lines[pos]).group(1)  # type: ignore[union-attr]
        lines.insert(pos + 1, f"{indent}  expected: {json.dumps(value)}")
    path.write_text("\n".join(lines) + ("\n" if text.endswith("\n") else ""), encoding="utf-8")
    res.filled = len(missing)
    return res


def fill_all(content_dir: Path, only: str | None = None, mode: str | None = None) -> list[FillResult]:
    return [fill_file(p, mode) for p in problem_files(content_dir) if not only or only in p.name]
