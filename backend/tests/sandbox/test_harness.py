"""Harness behaviour for each problem shape (runs in local mode: fast, no Docker)."""
import pytest

from app.sandbox.checker import judge
from app.sandbox.service import execute_sync
from app.sandbox.types import Limits, RunRequest, Verdict

pytestmark = pytest.mark.sandbox


def run(code, kind, entry, signature, inputs, expected, comparator=None):
    req = RunRequest("python", code, kind, entry, signature, inputs, Limits(per_test_ms=2000))
    return judge(execute_sync(req, mode="local"), inputs, expected, comparator, 2000)


def test_class_problem_operations():
    code = (
        "class Counter:\n"
        "    def __init__(self, start):\n"
        "        self.n = start\n"
        "    def add(self, k):\n"
        "        self.n += k\n"
        "    def get(self):\n"
        "        return self.n\n"
    )
    inputs = [{"operations": ["Counter", "add", "get", "add", "get"], "arguments": [[5], [2], [], [-1], []]}]
    j = run(code, "class", "Counter", {"class_name": "Counter"}, inputs, [[None, None, 7, None, 6]])
    assert j.verdict == Verdict.PASSED, j.first_failure


def test_tree_input_and_output():
    code = (
        "class Solution:\n"
        "    def mirror(self, root):\n"
        "        if root:\n"
        "            root.left, root.right = self.mirror(root.right), self.mirror(root.left)\n"
        "        return root\n"
    )
    sig = {"function": "mirror", "params": [{"name": "root", "type": "TreeNode"}], "returns": "TreeNode"}
    inputs = [{"root": [1, 2, 3, None, 4]}, {"root": []}]
    j = run(code, "function", "mirror", sig, inputs, [[1, 3, 2, None, None, 4], []])
    assert j.verdict == Verdict.PASSED, j.first_failure


def test_in_place_mutation_reads_back_param():
    code = "class Solution:\n    def sort_it(self, nums):\n        nums.sort()\n"
    sig = {"function": "sort_it", "params": [{"name": "nums", "type": "list[int]"}],
           "returns": "any", "mutates": "nums"}
    j = run(code, "function", "sort_it", sig, [{"nums": [3, 1, 2]}], [[1, 2, 3]])
    assert j.verdict == Verdict.PASSED, j.first_failure


def test_plain_function_without_solution_class():
    sig = {"function": "add", "params": [{"name": "a", "type": "int"}, {"name": "b", "type": "int"}]}
    j = run("def add(a, b):\n    return a + b\n", "function", "add", sig, [{"a": 2, "b": 3}], [5])
    assert j.verdict == Verdict.PASSED


def test_missing_entry_point_is_runtime_error():
    sig = {"function": "add", "params": []}
    j = run("def other():\n    pass\n", "function", "add", sig, [{}], [1])
    assert j.verdict == Verdict.RUNTIME_ERROR
    assert "add" in j.message


def test_traceback_hides_harness_frames():
    sig = {"function": "f", "params": []}
    j = run("def f():\n    return [][1]\n", "function", "f", sig, [{}], [1])
    assert j.verdict == Verdict.RUNTIME_ERROR
    err = j.first_failure.error
    assert "IndexError" in err and "harness" not in err
