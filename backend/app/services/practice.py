"""Mode-specific scoring for debugging, refactoring and design-pattern problems (Phases 9-11).

Correctness is still decided only by the tests (checker.judge). This module adds the
*quality* part of the score, computed on the HOST from the code's text and its parsed
syntax tree. The submitted code is parsed with `ast.parse` and never executed here, so
looking at untrusted code this way is safe.

- debug:    how many lines you changed compared with the buggy program, next to the size
            of the intended fix. A focused fix scores best; rewriting everything still
            passes the tests but is called out.
- refactor: before/after metrics (longest function, deepest nesting, branch count,
            duplicated lines, one-letter names). The AI rubric is added by the coach.
- pattern:  the author's structure_check (trusted content, like generators) on your code.
"""
from __future__ import annotations

import ast
import difflib
from collections import Counter
from dataclasses import asdict, dataclass

from app.db import models as m


# ------------------------------------------------------------------ debug


def changed_lines(before: str, after: str) -> int:
    """Lines added, removed or edited, ignoring blank lines and indentation-only noise.

    An edited line counts once (a "replace" of n lines by k lines counts max(n, k)), so
    fixing `<` to `<=` on one line is 1, not 2.
    """
    a = [ln.strip() for ln in before.splitlines() if ln.strip()]
    b = [ln.strip() for ln in after.splitlines() if ln.strip()]
    total = 0
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if tag != "equal":
            total += max(i2 - i1, j2 - j1)
    return total


def debug_quality(problem: m.Problem, code: str, passed: bool) -> dict:
    bug = (problem.mode_data or {}).get("bug") or {}
    ideal = len(bug.get("lines", [])) or 1
    n = changed_lines(problem.starter_code.get("python", ""), code)
    # 100 for a fix no bigger than the intended one, falling to 40 for a rewrite. Only
    # meaningful once the tests pass.
    if not passed:
        score = None
    elif n <= ideal:
        score = 100
    else:
        score = max(40, round(100 - 10 * (n - ideal)))
    verdict = ("focused fix" if n <= ideal + 1 else "larger change than needed" if n <= ideal + 6
               else "this rewrote much of the program: try finding the single faulty spot")
    # "score" starts as the measured part; an AI rubric later replaces it with the combination.
    return {"type": "debug", "lines_changed": n, "ideal_lines": ideal, "fix_score": score, "score": score,
            "note": verdict}


# ------------------------------------------------------------------ refactor metrics


@dataclass
class Metrics:
    lines: int              # non-blank, non-comment lines
    functions: int
    longest_function: int   # lines
    max_nesting: int        # deepest if/for/while/with/try inside a function
    branches: int           # decision points (if/for/while/and/or/except/ternary/match case)
    duplicate_lines: int    # repeated non-trivial lines (copy-paste signal)
    short_names: int        # one-letter variable/argument names other than i, j, k, _, x, y, n

    def as_dict(self) -> dict:
        return asdict(self)


_BLOCKS = (ast.If, ast.For, ast.While, ast.With, ast.Try, ast.AsyncFor, ast.AsyncWith, ast.Match)
_OK_SHORT = {"i", "j", "k", "_", "x", "y", "n", "m", "a", "b"}


def metrics(source: str) -> Metrics | None:
    """None if the code doesn't parse (the tests will already have said so)."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    code_lines = [ln.strip() for ln in source.splitlines() if ln.strip() and not ln.strip().startswith("#")]

    funcs = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    longest = max(((f.end_lineno or f.lineno) - f.lineno + 1 for f in funcs), default=0)

    def depth(node: ast.AST, d: int = 0) -> int:
        best = d
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                best = max(best, depth(child, 0))
            else:
                best = max(best, depth(child, d + 1 if isinstance(child, _BLOCKS) else d))
        return best

    branches = 0
    for n in ast.walk(tree):
        if isinstance(n, (ast.If, ast.For, ast.While, ast.IfExp, ast.ExceptHandler, ast.AsyncFor, ast.match_case)):
            branches += 1
        elif isinstance(n, ast.BoolOp):
            branches += len(n.values) - 1
        elif isinstance(n, ast.comprehension):
            branches += 1 + len(n.ifs)

    trivial = {"return", "pass", "else:", "try:", "break", "continue", "return None", "return True", "return False"}
    counts = Counter(ln for ln in code_lines if len(ln) > 12 and ln not in trivial and not ln.startswith(("def ", "class ", "@")))
    dups = sum(c - 1 for c in counts.values() if c > 1)

    names: set[str] = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            names.add(n.id)
        elif isinstance(n, ast.arg) and n.arg != "self":
            names.add(n.arg)
    short = sum(1 for nm in names if len(nm) == 1 and nm not in _OK_SHORT)

    return Metrics(len(code_lines), len(funcs), longest, depth(tree), branches, dups, short)


def metric_score(before: Metrics | None, after: Metrics | None) -> int | None:
    """0-100: how much the code improved on the measures a refactor should move.

    Each measure earns its share for getting smaller (or staying at an already good level).
    Getting worse costs its share. Line count is deliberately NOT a measure: clearer code is
    sometimes longer (named helpers), and golfing should not score.
    """
    if before is None or after is None:
        return None
    parts = []
    for attr, good in (("longest_function", 15), ("max_nesting", 2), ("branches", 6),
                       ("duplicate_lines", 0), ("short_names", 0)):
        b, a = getattr(before, attr), getattr(after, attr)
        if a <= good:
            parts.append(1.0)
        elif b <= good:  # was fine, now isn't
            parts.append(0.0)
        else:
            parts.append(max(0.0, min(1.0, (b - a) / (b - good))))
    return round(100 * sum(parts) / len(parts))


def refactor_quality(problem: m.Problem, code: str, passed: bool) -> dict:
    before = metrics(problem.starter_code.get("python", ""))
    after = metrics(code)
    return {
        "type": "refactor",
        "before": before.as_dict() if before else None,
        "after": after.as_dict() if after else None,
        "metric_score": (ms := metric_score(before, after) if passed else None),
        "score": ms,
        "goals": (problem.mode_data or {}).get("refactor_goals", []),
    }


# ------------------------------------------------------------------ patterns


def pattern_quality(problem: m.Problem, code: str, passed: bool) -> dict:
    from app.content.validator import run_structure_check

    data = problem.mode_data or {}
    check = data.get("structure_check")
    issues: list[str] = []
    if check:
        try:
            issues = run_structure_check(check, code)
        except Exception as exc:  # noqa: BLE001  (an author bug must not break submitting)
            issues = [f"(structure check could not run: {exc})"]
    return {
        "type": "pattern",
        "pattern": data.get("pattern"),
        "structure_issues": issues,
        "structure_ok": not issues,
        "structure_score": (st := (100 if not issues else max(0, 100 - 25 * len(issues))) if passed else None),
        "score": st,
    }


# How the measured part and the AI rubric (0-1) combine into the 0-100 score.
_WEIGHTS = {"debug": ("fix_score", 0.5), "refactor": ("metric_score", 0.4), "pattern": ("structure_score", 0.4)}


def final_score(mode: str, measured: dict, rubric_pct: float) -> int:
    key, w = _WEIGHTS[mode]
    part = measured.get(key)
    if part is None:  # e.g. code didn't parse for metrics: the rubric alone
        return round(100 * rubric_pct)
    return round(w * part + (1 - w) * 100 * rubric_pct)


def quality(problem: m.Problem, code: str, passed: bool) -> dict | None:
    """The mode-specific report for a Submit (None for ordinary problems)."""
    if problem.mode == "debug":
        return debug_quality(problem, code, passed)
    if problem.mode == "refactor":
        return refactor_quality(problem, code, passed)
    if problem.mode == "pattern":
        return pattern_quality(problem, code, passed)
    return None
