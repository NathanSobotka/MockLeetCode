"""Host-side judging: compare sandbox outputs to expected values and pick a verdict.

Comparator specs (from the problem YAML, stored in problems.comparator):
  {"type": "exact"}
  {"type": "unordered"}              top-level list order doesn't matter
  {"type": "unordered_nested"}       inner lists AND outer list order don't matter
  {"type": "float", "tol": 1e-6}     numbers (also nested) within tolerance
  {"type": "checker", "code": "..."} trusted author code defining
                                      check(input, expected, actual) -> bool
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from typing import Any, Callable

from app.sandbox.types import RunOutcome, TestOutcome, Verdict


def _canon(v: Any) -> str:
    return json.dumps(v, sort_keys=True, separators=(",", ":"))


def _float_eq(a: Any, b: Any, tol: float) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return math.isclose(a, b, rel_tol=tol, abs_tol=tol)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_float_eq(x, y, tol) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_float_eq(a[k], b[k], tol) for k in a)
    return a == b


def _exact_eq(a: Any, b: Any) -> bool:
    # bool and int must not be confused (True == 1 in Python).
    if isinstance(a, bool) != isinstance(b, bool):
        return False
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_exact_eq(x, y) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_exact_eq(a[k], b[k]) for k in a)
    if isinstance(a, float) or isinstance(b, float):
        return isinstance(a, (int, float)) and isinstance(b, (int, float)) and math.isclose(
            a, b, rel_tol=1e-9, abs_tol=1e-9
        )
    return a == b


def make_comparator(spec: dict | None) -> Callable[[dict, Any, Any], bool]:
    spec = spec or {"type": "exact"}
    kind = spec.get("type", "exact")
    if kind == "exact":
        return lambda _i, exp, act: _exact_eq(exp, act)
    if kind == "unordered":

        def unordered(_i, exp, act):
            if not isinstance(exp, list) or not isinstance(act, list):
                return _exact_eq(exp, act)
            return sorted(map(_canon, exp)) == sorted(map(_canon, act))

        return unordered
    if kind == "unordered_nested":

        def norm(v):
            if isinstance(v, list):
                inner = [sorted(map(_canon, x)) if isinstance(x, list) else _canon(x) for x in v]
                return sorted(map(_canon, inner))
            return v

        return lambda _i, exp, act: norm(exp) == norm(act)
    if kind == "float":
        tol = float(spec.get("tol", 1e-6))
        return lambda _i, exp, act: _float_eq(exp, act, tol)
    if kind == "checker":
        ns: dict = {}
        exec(compile(spec["code"], "<checker>", "exec"), ns)  # trusted content, not user code
        check = ns["check"]
        return lambda inp, exp, act: bool(check(inp, exp, act))
    raise ValueError(f"unknown comparator type: {kind}")


@dataclass
class CaseResult:
    index: int
    status: str  # passed | wrong_answer | runtime_error | time_limit_exceeded | memory_limit_exceeded | not_run
    input: dict
    expected: Any
    actual: Any = None
    stdout: str = ""
    error: str | None = None
    ms: float | None = None


@dataclass
class Judgement:
    verdict: Verdict
    passed: int
    total: int
    cases: list[CaseResult] = field(default_factory=list)
    first_failure: CaseResult | None = None
    message: str | None = None
    runtime_ms: float | None = None


def judge(
    outcome: RunOutcome,
    inputs: list[dict],
    expected: list[Any],
    comparator: dict | None,
    per_test_ms: int,
) -> Judgement:
    """Turn a raw RunOutcome into per-case results and an overall verdict.

    For an input with no known answer (custom input when the reference run
    failed), pass the sentinel `NO_EXPECTED` as its expected value.
    """
    total = len(inputs)
    if outcome.internal_error:
        return Judgement(Verdict.INTERNAL_ERROR, 0, total, message=outcome.internal_error)

    if outcome.load_error is not None:
        verdict = Verdict.MEMORY_LIMIT_EXCEEDED if outcome.oom_killed else Verdict.RUNTIME_ERROR
        first = CaseResult(0, verdict.value, inputs[0] if inputs else {}, _expose(expected, 0),
                           error=outcome.load_error)
        return Judgement(verdict, 0, total, cases=[first], first_failure=first, message=outcome.load_error)

    compare = make_comparator(comparator)
    by_index: dict[int, TestOutcome] = {t.index: t for t in outcome.tests}
    cases: list[CaseResult] = []
    passed = 0
    first_failure: CaseResult | None = None
    abnormal_assigned = False

    for i, inp in enumerate(inputs):
        exp = expected[i]
        t = by_index.get(i)
        case = CaseResult(i, "not_run", inp, _expose(expected, i))
        if t is None:
            # The run stopped before this test reported. Blame the first missing test.
            if not abnormal_assigned:
                abnormal_assigned = True
                if outcome.oom_killed:
                    case.status = Verdict.MEMORY_LIMIT_EXCEEDED.value
                    case.error = "Memory limit exceeded"
                elif outcome.timed_out:
                    case.status = Verdict.TIME_LIMIT_EXCEEDED.value
                    case.error = f"Time limit exceeded ({per_test_ms} ms per test)"
                elif outcome.output_overflow:
                    case.status = Verdict.RUNTIME_ERROR.value
                    case.error = "Output limit exceeded"
                else:
                    case.status = Verdict.RUNTIME_ERROR.value
                    case.error = outcome.crashed or "Process exited unexpectedly"
        else:
            case.stdout, case.ms = t.stdout, t.ms
            if t.status == "memory":
                case.status, case.error = Verdict.MEMORY_LIMIT_EXCEEDED.value, "Memory limit exceeded"
            elif t.status == "error":
                case.status, case.error = Verdict.RUNTIME_ERROR.value, t.error
            elif t.ms is not None and t.ms > per_test_ms:
                case.status = Verdict.TIME_LIMIT_EXCEEDED.value
                case.error = f"Took {t.ms:.0f} ms (limit {per_test_ms} ms)"
                case.actual = t.value
            else:
                case.actual = t.value
                if exp is NO_EXPECTED:
                    case.status = "passed"  # custom input without a reference answer
                else:
                    try:
                        ok = compare(inp, exp, t.value)
                    except Exception as exc:  # noqa: BLE001
                        ok = False
                        case.error = f"Checker error: {exc}"
                    case.status = "passed" if ok else Verdict.WRONG_ANSWER.value
        if case.status == "passed":
            passed += 1
        elif case.status != "not_run" and first_failure is None:
            first_failure = case
        cases.append(case)

    if first_failure is None and passed < total:
        # Should not happen, but never report Passed with missing results.
        first_failure = next((c for c in cases if c.status != "passed"), None)
        if first_failure is not None and first_failure.status == "not_run":
            first_failure.status = Verdict.RUNTIME_ERROR.value
            first_failure.error = outcome.crashed or "Test did not run"

    verdict = Verdict.PASSED if first_failure is None else Verdict(first_failure.status)
    times = [c.ms for c in cases if c.ms is not None]
    return Judgement(
        verdict,
        passed,
        total,
        cases=cases,
        first_failure=first_failure,
        runtime_ms=round(sum(times), 3) if times else None,
    )


class _NoExpected:
    def __repr__(self) -> str:
        return "NO_EXPECTED"


NO_EXPECTED: Any = _NoExpected()


def _expose(expected: list[Any], i: int) -> Any:
    if i >= len(expected):
        return None
    v = expected[i]
    return None if v is NO_EXPECTED else v
