"""SQL problems (Databases track): the harness runs ONE read-only query against SQLite.

Runs in both sandbox modes: the protections here come from the harness itself (an authorizer
on the connection), not from the container, so they must hold in local mode too.
"""
import pytest

from app.sandbox.checker import judge
from app.sandbox.service import execute_sync
from app.sandbox.types import Limits, RunRequest, Verdict
from tests.conftest import sandbox_modes

pytestmark = pytest.mark.sandbox

SIG = {"tables": {
    "Employees": ["id INTEGER PRIMARY KEY", "name TEXT", "dept TEXT", "salary INTEGER"],
}}
DATA = {"Employees": [[1, "Ana", "eng", 120], [2, "Bo", "eng", 100], [3, "Cy", "ops", 90]]}


def run(code, mode, inputs=None, expected=None, comparator=None):
    inputs = inputs or [DATA]
    req = RunRequest("sql", code, "sql", "", SIG, inputs, Limits(per_test_ms=2000))
    out = execute_sync(req, mode=mode)
    return out, judge(out, inputs, expected or [None] * len(inputs), comparator, 2000)


@pytest.mark.parametrize("mode", sandbox_modes())
def test_query_rows_come_back_as_lists_in_order(mode):
    _, j = run("SELECT name, salary FROM Employees WHERE dept = 'eng' ORDER BY salary;", mode,
               expected=[[["Bo", 100], ["Ana", 120]]])
    assert j.verdict == Verdict.PASSED, j.first_failure


@pytest.mark.parametrize("mode", sandbox_modes())
def test_unordered_comparator_ignores_row_order_and_whole_floats_become_ints(mode):
    # AVG gives 110.0 for eng; the harness prints it as 110 so it equals a SUM-style answer.
    _, j = run("SELECT dept, AVG(salary) FROM Employees GROUP BY dept", mode,
               expected=[[["ops", 90], ["eng", 110]]], comparator={"type": "unordered"})
    assert j.verdict == Verdict.PASSED, j.first_failure


@pytest.mark.parametrize("mode", sandbox_modes())
def test_each_test_gets_a_fresh_database(mode):
    inputs = [DATA, {"Employees": []}]
    _, j = run("SELECT COUNT(*) FROM Employees", mode, inputs=inputs, expected=[[[3]], [[0]]])
    assert j.verdict == Verdict.PASSED, j.first_failure


@pytest.mark.parametrize("mode", sandbox_modes())
@pytest.mark.parametrize("query", [
    "DELETE FROM Employees",
    "UPDATE Employees SET salary = 0",
    "INSERT INTO Employees VALUES (9, 'x', 'y', 1)",
    "DROP TABLE Employees",
    "CREATE TABLE t (x)",
    "ATTACH DATABASE 'stolen.db' AS s",
    "PRAGMA table_info(Employees)",
])
def test_only_reading_is_allowed(mode, query):
    out, j = run(query, mode)
    assert j.verdict != Verdict.PASSED
    assert out.load_error and ("not authorized" in out.load_error or "must return rows" in out.load_error)


@pytest.mark.parametrize("mode", sandbox_modes())
def test_two_statements_are_rejected(mode):
    out, _ = run("SELECT 1; DELETE FROM Employees", mode)
    assert out.load_error and "one statement" in out.load_error


@pytest.mark.parametrize("mode", sandbox_modes())
def test_mistakes_are_reported_before_any_test_runs(mode):
    out, j = run("SELEC name FROM Employees", mode)
    assert "syntax error" in out.load_error
    out, j = run("SELECT nickname FROM Employees", mode)
    assert "no such column: nickname" in out.load_error
    assert j.verdict == Verdict.RUNTIME_ERROR


@pytest.mark.parametrize("mode", sandbox_modes())
def test_window_functions_and_ctes_work(mode):
    q = """
    WITH ranked AS (
      SELECT name, dept, RANK() OVER (PARTITION BY dept ORDER BY salary DESC) AS r FROM Employees
    )
    SELECT name FROM ranked WHERE r = 1 ORDER BY name
    """
    _, j = run(q, mode, expected=[[["Ana"], ["Cy"]]])
    assert j.verdict == Verdict.PASSED, j.first_failure
