"""Phases 9-11: quality scoring for debug / refactor / pattern problems (host-side, parse-only)."""
import pytest
from pydantic import ValidationError

from app.content.schema import ProblemSpec
from app.content.validator import run_structure_check
from app.db import models as m
from app.services import practice

BUGGY = """class Solution:
    def total(self, xs):
        s = 0
        for i in range(len(xs) - 1):
            s += xs[i]
        return s
"""
FIXED = BUGGY.replace("range(len(xs) - 1)", "range(len(xs))")


def problem(mode="debug", **data):
    return m.Problem(mode=mode, starter_code={"python": BUGGY}, mode_data=data)


def test_changed_lines_counts_an_edit_once_and_ignores_blank_and_indent_noise():
    assert practice.changed_lines(BUGGY, FIXED) == 1
    assert practice.changed_lines(BUGGY, BUGGY.replace("\n", "\n\n")) == 0
    assert practice.changed_lines(BUGGY, BUGGY.replace("        s = 0", "    s = 0")) == 0
    rewrite = "class Solution:\n    def total(self, xs):\n        return sum(xs)\n"
    assert practice.changed_lines(BUGGY, rewrite) == 4


def test_debug_quality_rewards_a_focused_fix():
    p = problem(bug={"lines": [4], "summary": "off by one"})
    q = practice.debug_quality(p, FIXED, passed=True)
    assert (q["lines_changed"], q["ideal_lines"], q["score"], q["note"]) == (1, 1, 100, "focused fix")
    rewrite = "class Solution:\n    def total(self, xs):\n        return sum(xs)\n"
    q = practice.debug_quality(p, rewrite, passed=True)
    assert q["score"] == 70 and "larger" in q["note"]
    assert practice.debug_quality(p, BUGGY, passed=False)["score"] is None


def test_final_score_combines_measurement_and_rubric():
    assert practice.final_score("debug", {"fix_score": 100}, 0.5) == 75
    assert practice.final_score("refactor", {"metric_score": 50}, 1.0) == 80
    assert practice.final_score("pattern", {"structure_score": None}, 0.75) == 75


MESSY = """def price(items, c):
    t = 0
    for it in items:
        if it["type"] == "book":
            if c == "gold":
                t = t + it["price"] * 0.8
            else:
                if c == "silver":
                    t = t + it["price"] * 0.9
                else:
                    t = t + it["price"]
        else:
            if c == "gold":
                t = t + it["price"] * 0.8
            else:
                t = t + it["price"]
    return t
"""
CLEAN = """DISCOUNT = {"gold": 0.8, "silver": 0.9}


def unit_price(item, tier):
    rate = DISCOUNT.get(tier, 1.0)
    if item["type"] != "book" and tier == "silver":
        rate = 1.0
    return item["price"] * rate


def price(items, tier):
    return sum(unit_price(item, tier) for item in items)
"""


def test_metrics_and_score_reward_a_real_refactor():
    before, after = practice.metrics(MESSY), practice.metrics(CLEAN)
    assert before.max_nesting > after.max_nesting
    assert before.duplicate_lines >= 2 and after.duplicate_lines == 0
    assert before.short_names == 2 and after.short_names == 0  # `c` and `t`
    assert practice.metric_score(before, after) >= 80
    assert practice.metric_score(before, before) < practice.metric_score(before, after)
    assert practice.metrics("def broken(:\n") is None


def test_refactor_quality_needs_passing_tests_for_a_score():
    p = m.Problem(mode="refactor", starter_code={"python": MESSY}, mode_data={"refactor_goals": ["one place per discount"]})
    q = practice.refactor_quality(p, CLEAN, passed=True)
    assert q["metric_score"] >= 80 and q["goals"] == ["one place per discount"]
    assert practice.refactor_quality(p, CLEAN, passed=False)["metric_score"] is None


CHECK = '''
def check(tree, source):
    classes = {n.name for n in ast.walk(tree) if isinstance(n, ast.ClassDef)}
    return [] if "Subject" in classes else ["no Subject class"]
'''


def test_structure_check_parses_but_never_runs_user_code():
    assert run_structure_check(CHECK, "class Subject:\n    pass\n") == []
    assert run_structure_check(CHECK, "import os\nos.remove('x')\n") == ["no Subject class"]  # parsed only
    assert run_structure_check(CHECK, "def (:") [0].startswith("code does not parse")
    p = m.Problem(mode="pattern", starter_code={"python": ""}, mode_data={"pattern": "observer", "structure_check": CHECK})
    q = practice.pattern_quality(p, "class Other: pass\n", passed=True)
    assert (q["structure_ok"], q["structure_score"], q["structure_issues"]) == (False, 75, ["no Subject class"])
    assert practice.quality(m.Problem(mode="solve"), "x", True) is None


BASE = dict(
    slug="x-y", title="X", difficulty="easy", concepts=["arrays"], description="d",
    examples=[{"input": {"xs": [1]}, "output": 1}],
    signature={"function": "total", "params": [{"name": "xs", "type": "list[int]"}], "returns": "int"},
    starter_code={"python": BUGGY}, reference_solution={"python": FIXED}, complexity={"time": "O(n)", "space": "O(1)"},
    hints={1: "a", 2: "b", 3: "c", 4: "d"}, tests={"visible": [{"input": {"xs": [1]}, "expected": 1}]},
)


@pytest.mark.parametrize("extra,msg", [
    ({"mode": "debug"}, "needs a `bug` block"),
    ({"bug": {"lines": [4], "summary": "s"}}, "needs a `bug` block"),
    ({"mode": "debug", "bug": {"lines": [99], "summary": "s"}}, "past the end"),
    ({"mode": "refactor"}, "needs refactor_goals"),
    ({"mode": "pattern"}, "needs `pattern`"),
    ({"mode": "pattern", "pattern": "observer", "structure_check": "x = 1"}, r"check\(tree, source\)"),
])
def test_schema_rules_per_mode(extra, msg):
    with pytest.raises(ValidationError, match=msg):
        ProblemSpec.model_validate({**BASE, **extra})


def test_valid_debug_spec():
    spec = ProblemSpec.model_validate({**BASE, "mode": "debug", "bug": {"lines": [4], "summary": "range stops early"}})
    assert spec.mode == "debug" and spec.bug.lines == [4]
