"""Problem statements must agree with their own test data.

The validator already guarantees that every expected output comes from the reference
solution, so wrong *answers* can't slip in. What it can't see is prose: a constraint that
promises `1 <= x` while a test uses 0, or a generator that produces inputs one past the
stated maximum. A solution that relies on the promise then fails a test it "should" pass.
`app.content.audit` reads the constraint lines and checks every example, visible, hidden
and generated input against them. Skip with: pytest -m "not content"."""
import pytest

from app.content import consistency
from app.content.audit import Report, audit, check_constraints

pytestmark = pytest.mark.content


@pytest.fixture(scope="module")
def report() -> Report:
    return audit()  # one pass over all 622 files, shared by the zero-findings tests


def test_every_input_respects_the_stated_constraints(report):
    bad = [f for f in report.findings if f.kind == "constraint"]
    assert not bad, "\n".join(f"{f.slug} [{f.where}]: {f.detail}" for f in bad)


def test_every_problem_is_consistent(report):
    """Keys match the signature, types match, no contradictory tests, smallest sizes are
    tested, and the description names every parameter (app/content/consistency.py)."""
    bad = [f for f in report.findings if f.kind == "consistency"]
    assert not bad, "\n".join(f"{f.slug} [{f.where}]: {f.detail}" for f in bad)


def _fn_spec(**over):
    spec = {
        "slug": "fake", "description": "Return the sum of `nums`.", "constraints": [],
        "signature": {"function": "f", "params": [{"name": "nums", "type": "list[int]"}], "returns": "int"},
        "examples": [{"input": {"nums": [1, 2]}, "output": 3}],
        "tests": {"visible": [], "hidden": []},
    }
    spec.update(over)
    return spec


@pytest.mark.parametrize("over, check", [
    ({"examples": [{"input": {"numbers": [1]}, "output": 1}]}, "keys"),
    ({"examples": [{"input": {"nums": [1, True]}, "output": 2}]}, "types"),      # bool is not int
    ({"examples": [{"input": {"nums": [1]}, "output": "1"}]}, "types"),
    ({"examples": [{"input": {"nums": [1]}, "output": 1}, {"input": {"nums": [1]}, "output": 2}]}, "clash"),
    ({"constraints": ["0 <= len(nums) <= 5"]}, "edges"),                         # [] never tested
    ({"description": "Return the the sum of `nums`."}, "text"),
    ({"description": "Return the sum."}, "text"),                                # `nums` never named
    ({"constraints": ["1 <= len(values) <= 5"]}, "text"),                        # not a parameter
    ({"description": "Return the sum of `nums` and recieve a prize."}, "text"),  # misspelling
    ({"description": "Return the sum of `nums` (see Example 2."}, "text"),       # bracket + Example 2 of 1
    ({"description": "Sum `nums`, counting letters and digits.",
      "examples": [{"input": {"nums": [1, 2]}, "output": 3, "explanation": "Only letters count."}]}, "text"),
])
def test_consistency_catches(over, check):
    assert check in {c for c, _, _ in consistency.check(_fn_spec(**over))}


def test_consistency_accepts_a_clean_problem():
    # Wording that must NOT be flagged: a half-open interval, a quoted bracket, a rule restated
    # with a line break in the middle ("letters and\ndigits").
    clean = _fn_spec(constraints=["2 <= len(nums) <= 5"],
                     description="Sum `nums` over [0, n), keeping letters and\ndigits; a \"]\" is text.",
                     examples=[{"input": {"nums": [1, 2]}, "output": 3, "explanation": "Keep letters and digits."}])
    assert consistency.check(clean) == []


def _sql_spec(query, comparator="exact", description="List the names, in name order."):
    rows = [[1, "b"], [2, "a"], [3, "a"]]
    return {
        "slug": "fake-sql", "kind": "sql", "comparator": comparator, "description": description,
        "constraints": [], "signature": {"tables": {"People": ["id INTEGER PRIMARY KEY", "name TEXT"]}},
        "reference_solution": {"sql": query},
        "examples": [{"input": {"People": rows}, "output": None}], "tests": {"visible": [], "hidden": []},
    }


@pytest.mark.parametrize("spec, problem", [
    (_sql_spec("SELECT id, name FROM People ORDER BY name, id"), None),        # fully ordered
    (_sql_spec("SELECT id, name FROM People ORDER BY name"), "insertion"),     # tie between the two "a"s
    (_sql_spec("SELECT name FROM People", "unordered", "Return the names in any order."), None),
    (_sql_spec("SELECT name FROM People", "unordered", "Return the names."), "doesn't say"),
])
def test_sql_row_order_checks(spec, problem):
    spec["examples"][0]["output"] = [[0, ""], [0, ""]]  # two rows: order matters for `exact`
    found = [d for c, _, d in consistency.check(spec) if c == "sql"]
    assert (problem is None and not found) or any(problem in d for d in found), found


@pytest.mark.parametrize("level, ok", [
    ([], True), ([1], True), ([1, None, 2], True), ([1, 2, 3, None, None, 4, 5], True),
    ([None], True), ([1, None, None, 2], False), ([None, 1], False),
])
def test_tree_shapes(level, ok):
    assert consistency.tree_ok(level) is ok


def _spec(constraints, inputs):
    return {
        "slug": "fake",
        "constraints": constraints,
        "examples": [{"input": i, "output": None} for i in inputs],
        "tests": {"visible": [], "hidden": []},
    }


@pytest.mark.parametrize(
    "constraint, inp",
    [
        ("1 <= len(nums) <= 3", {"nums": [1, 2, 3, 4]}),
        ("1 <= nums[i] <= 100", {"nums": [5, 0]}),
        ("-2 * 10^9 <= target <= 2 * 10^9", {"target": 2_000_000_001}),
        ("1 <= days <= len(weights) <= 5 * 10^4", {"weights": [7, 1], "days": 5}),
    ],
)
def test_the_checker_catches_violations(constraint, inp):
    # Guards the guard: if the parser regressed and silently skipped everything,
    # the test above would pass forever.
    rep = Report()
    check_constraints(_spec([constraint], [inp]), rep, with_generated=False)
    assert [f.kind for f in rep.findings] == ["constraint"], (constraint, rep)


def test_the_checker_accepts_valid_inputs():
    rep = Report()
    spec = _spec(["1 <= days <= len(weights) <= 5 * 10^4", "1 <= weights[i] <= 500"],
                 [{"weights": [7, 1], "days": 2}])
    check_constraints(spec, rep, with_generated=False)
    assert rep.findings == [] and rep.constraints_checked > 0


def test_prose_constraints_are_checked():
    """Constraints written in words (consistency.PROSE) still catch a breaking input."""
    from app.content.audit import check_prose
    spec = {"slug": "single-number", "constraints": ["1 <= len(nums) <= 30001 (always odd)"],
            "examples": [{"input": {"nums": [1, 1]}, "output": None}], "tests": {"visible": [], "hidden": []}}
    rep = Report()
    check_prose(spec, rep, with_generated=False)
    assert [f.where for f in rep.findings] == ["1 <= len(nums) <= 30001 (always odd)"]
    spec["constraints"] = ["reworded"]  # wording changed without updating the rule: flagged
    rep = Report()
    check_prose(spec, rep, with_generated=False)
    assert "no longer matches" in rep.findings[0].detail
