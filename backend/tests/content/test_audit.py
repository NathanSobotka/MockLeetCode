"""Problem statements must agree with their own test data.

The validator already guarantees that every expected output comes from the reference
solution, so wrong *answers* can't slip in. What it can't see is prose: a constraint that
promises `1 <= x` while a test uses 0, or a generator that produces inputs one past the
stated maximum. A solution that relies on the promise then fails a test it "should" pass.
`app.content.audit` reads the constraint lines and checks every example, visible, hidden
and generated input against them. Skip with: pytest -m "not content"."""
import pytest

from app.content.audit import Report, audit, check_constraints

pytestmark = pytest.mark.content


def test_every_input_respects_the_stated_constraints():
    rep = audit()
    bad = [f for f in rep.findings if f.kind == "constraint"]
    assert not bad, "\n".join(f"{f.slug} [{f.where}]: {f.detail}" for f in bad)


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
