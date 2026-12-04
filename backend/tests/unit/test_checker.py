from app.sandbox.checker import NO_EXPECTED, judge, make_comparator
from app.sandbox.types import RunOutcome, TestOutcome, Verdict

INPUTS = [{"x": 1}, {"x": 2}, {"x": 3}]


def ok(i, v, ms=1.0):
    return TestOutcome(index=i, status="ok", value=v, ms=ms)


def test_exact_distinguishes_bool_and_int():
    cmp = make_comparator({"type": "exact"})
    assert cmp({}, 1, 1)
    assert not cmp({}, True, 1)
    assert not cmp({}, [1, 2], [2, 1])


def test_unordered_and_nested():
    assert make_comparator({"type": "unordered"})({}, [1, 2, 2], [2, 1, 2])
    assert not make_comparator({"type": "unordered"})({}, [1, 2], [1, 2, 2])
    nested = make_comparator({"type": "unordered_nested"})
    assert nested({}, [["a", "b"], ["c"]], [["c"], ["b", "a"]])
    assert not nested({}, [["a", "b"]], [["a", "c"]])


def test_float_tolerance():
    cmp = make_comparator({"type": "float", "tol": 1e-5})
    assert cmp({}, [1.0, 2.5], [1.000001, 2.5])
    assert not cmp({}, 1.0, 1.1)


def test_checker_comparator():
    cmp = make_comparator({"type": "checker", "code": "def check(i, e, a):\n    return a % 2 == e % 2\n"})
    assert cmp({}, 4, 10)
    assert not cmp({}, 4, 3)


def test_all_pass():
    out = RunOutcome(tests=[ok(0, 2), ok(1, 4), ok(2, 6)])
    j = judge(out, INPUTS, [2, 4, 6], None, 1000)
    assert j.verdict == Verdict.PASSED and j.passed == 3 and j.first_failure is None


def test_wrong_answer_reports_first_failure():
    out = RunOutcome(tests=[ok(0, 2), ok(1, 5), ok(2, 7)])
    j = judge(out, INPUTS, [2, 4, 6], None, 1000)
    assert j.verdict == Verdict.WRONG_ANSWER
    assert j.first_failure.index == 1
    assert j.first_failure.expected == 4 and j.first_failure.actual == 5
    assert j.passed == 1


def test_runtime_error():
    out = RunOutcome(tests=[ok(0, 2), TestOutcome(index=1, status="error", error="ZeroDivisionError")])
    j = judge(out, INPUTS, [2, 4, 6], None, 1000)
    assert j.verdict == Verdict.RUNTIME_ERROR
    assert j.first_failure.index == 1


def test_timeout_blames_first_unreported_test():
    out = RunOutcome(tests=[ok(0, 2)], timed_out=True)
    j = judge(out, INPUTS, [2, 4, 6], None, 1000)
    assert j.verdict == Verdict.TIME_LIMIT_EXCEEDED
    assert j.first_failure.index == 1
    assert j.cases[2].status == "not_run"


def test_slow_but_finished_test_is_tle():
    out = RunOutcome(tests=[ok(0, 2), ok(1, 4, ms=1500), ok(2, 6)])
    j = judge(out, INPUTS, [2, 4, 6], None, 1000)
    assert j.verdict == Verdict.TIME_LIMIT_EXCEEDED


def test_oom_kill_is_mle():
    out = RunOutcome(tests=[], oom_killed=True, crashed="killed")
    j = judge(out, INPUTS, [2, 4, 6], None, 1000)
    assert j.verdict == Verdict.MEMORY_LIMIT_EXCEEDED


def test_harness_memory_error_is_mle():
    out = RunOutcome(tests=[TestOutcome(index=0, status="memory", error="MemoryError")])
    j = judge(out, INPUTS[:1], [2], None, 1000)
    assert j.verdict == Verdict.MEMORY_LIMIT_EXCEEDED


def test_load_error_is_runtime_error():
    out = RunOutcome(tests=[], load_error="SyntaxError: invalid syntax")
    j = judge(out, INPUTS, [2, 4, 6], None, 1000)
    assert j.verdict == Verdict.RUNTIME_ERROR
    assert "SyntaxError" in j.message


def test_crash_without_results_is_runtime_error():
    out = RunOutcome(tests=[ok(0, 2)], crashed="Process ended unexpectedly (exit code 3)")
    j = judge(out, INPUTS, [2, 4, 6], None, 1000)
    assert j.verdict == Verdict.RUNTIME_ERROR
    assert j.first_failure.index == 1


def test_internal_error_is_not_blamed_on_user():
    out = RunOutcome(tests=[], internal_error="Docker sandbox failed")
    j = judge(out, INPUTS, [2, 4, 6], None, 1000)
    assert j.verdict == Verdict.INTERNAL_ERROR


def test_custom_input_without_expected_passes_if_it_runs():
    out = RunOutcome(tests=[ok(0, 99)])
    j = judge(out, INPUTS[:1], [NO_EXPECTED], None, 1000)
    assert j.verdict == Verdict.PASSED
    assert j.cases[0].expected is None and j.cases[0].actual == 99
