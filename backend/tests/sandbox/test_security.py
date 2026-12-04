"""Proof that hostile or broken code is contained.

Tests parametrized with sandbox_modes() run in BOTH local and docker mode
(docker variants skip when Docker isn't available). Network, filesystem and
non-root tests are docker-only: local mode cannot provide those guarantees.
"""
import subprocess
import time

import pytest

from app.sandbox.checker import NO_EXPECTED, judge
from app.sandbox.service import execute_sync
from app.sandbox.types import Limits, RunRequest, Verdict
from tests.conftest import sandbox_modes

pytestmark = pytest.mark.sandbox

SIG = {"function": "f", "params": [{"name": "x", "type": "int"}], "returns": "any"}


def run(mode: str, code: str, n_tests: int = 1, per_test_ms: int = 1000, expected=None):
    inputs = [{"x": i} for i in range(n_tests)]
    req = RunRequest("python", code, "function", "f", SIG, inputs, Limits(per_test_ms=per_test_ms))
    t0 = time.monotonic()
    outcome = execute_sync(req, mode=mode)
    elapsed = time.monotonic() - t0
    exp = expected if expected is not None else [NO_EXPECTED] * n_tests
    return judge(outcome, inputs, exp, {"type": "exact"}, per_test_ms), outcome, elapsed


# ------------------------------------------------------------------ both modes


@pytest.mark.parametrize("mode", sandbox_modes())
def test_correct_code_passes(mode):
    j, _, _ = run(mode, "def f(x):\n    return x * 2\n", n_tests=3, expected=[0, 2, 4])
    assert j.verdict == Verdict.PASSED
    assert j.passed == 3


@pytest.mark.parametrize("mode", sandbox_modes())
def test_infinite_loop_is_killed(mode):
    j, outcome, elapsed = run(mode, "def f(x):\n    while True:\n        pass\n", n_tests=5)
    assert j.verdict == Verdict.TIME_LIMIT_EXCEEDED
    assert outcome.timed_out
    assert j.first_failure.index == 0
    # Killed by the per-test watchdog, not after 5 x 1s. Docker adds startup time.
    assert elapsed < (8 if mode == "docker" else 4)


@pytest.mark.parametrize("mode", sandbox_modes())
def test_memory_hog_is_stopped(mode):
    code = (
        "def f(x):\n"
        "    hog = []\n"
        "    while True:\n"
        "        hog.append(bytearray(16 * 1024 * 1024))\n"
    )
    j, _, elapsed = run(mode, code, per_test_ms=5000)
    assert j.verdict == Verdict.MEMORY_LIMIT_EXCEEDED
    assert elapsed < 20


@pytest.mark.parametrize("mode", sandbox_modes())
def test_process_spawning_is_blocked(mode):
    code = (
        "import subprocess, sys\n"
        "def f(x):\n"
        "    procs = []\n"
        "    for _ in range(200):\n"
        "        procs.append(subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)']))\n"
        "    return len(procs)\n"
    )
    j, _, elapsed = run(mode, code, per_test_ms=5000)
    assert j.verdict == Verdict.RUNTIME_ERROR, j.first_failure
    assert elapsed < 20


@pytest.mark.parametrize("mode", sandbox_modes())
def test_print_flood_is_truncated(mode):
    j, _, _ = run(mode, "def f(x):\n    print('x' * 10_000_000)\n    return 1\n", expected=[1])
    assert j.verdict == Verdict.PASSED
    assert len(j.cases[0].stdout) < 20_000
    assert "truncated" in j.cases[0].stdout


@pytest.mark.parametrize("mode", sandbox_modes())
def test_raw_stdout_flood_is_cut_off(mode):
    code = (
        "import os\n"
        "def f(x):\n"
        "    chunk = b'y' * (1 << 20)\n"
        "    for _ in range(64):\n"
        "        os.write(1, chunk)\n"
        "    return 1\n"
    )
    req = RunRequest("python", code, "function", "f", SIG, [{"x": 0}],
                     Limits(per_test_ms=5000, stream_limit_bytes=4 * 1024 * 1024))
    outcome = execute_sync(req, mode=mode)
    j = judge(outcome, [{"x": 0}], [1], {"type": "exact"}, 5000)
    assert outcome.output_overflow
    assert j.verdict == Verdict.RUNTIME_ERROR
    assert "Output limit" in (j.first_failure.error or "")


@pytest.mark.parametrize("mode", sandbox_modes())
def test_secrets_are_not_visible(mode, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-should-not-leak")
    code = "import os\ndef f(x):\n    return sorted(k for k in os.environ if 'KEY' in k or 'ANTHROPIC' in k)\n"
    j, _, _ = run(mode, code, expected=[[]])
    assert j.verdict == Verdict.PASSED, j.first_failure


# ------------------------------------------------------------------ docker only


@pytest.mark.docker
def test_network_is_blocked(docker_required):
    code = (
        "import socket\n"
        "def f(x):\n"
        "    socket.create_connection(('1.1.1.1', 80), timeout=3)\n"
        "    return 'connected'\n"
    )
    j, _, _ = run("docker", code, per_test_ms=6000)
    assert j.verdict == Verdict.RUNTIME_ERROR
    assert "connected" not in str(j.first_failure.actual)
    assert "OSError" in j.first_failure.error or "unreachable" in j.first_failure.error.lower()


@pytest.mark.docker
def test_dns_is_blocked(docker_required):
    code = "import socket\ndef f(x):\n    return socket.getaddrinfo('example.com', 80)\n"
    j, _, _ = run("docker", code, per_test_ms=6000)
    assert j.verdict == Verdict.RUNTIME_ERROR
    assert "gaierror" in j.first_failure.error or "resolution" in j.first_failure.error.lower()


@pytest.mark.docker
def test_filesystem_is_read_only(docker_required):
    code = (
        "def f(x):\n"
        "    results = []\n"
        "    for path in ('/evil.txt', '/usr/evil.txt', '/sandbox/harness.py'):\n"
        "        try:\n"
        "            open(path, 'w').write('x')\n"
        "            results.append('wrote ' + path)\n"
        "        except OSError:\n"
        "            results.append('blocked')\n"
        "    return results\n"
    )
    j, _, _ = run("docker", code, expected=[["blocked", "blocked", "blocked"]])
    assert j.verdict == Verdict.PASSED, j.first_failure


@pytest.mark.docker
def test_runs_as_non_root(docker_required):
    j, _, _ = run("docker", "import os\ndef f(x):\n    return os.getuid()\n", expected=[10001])
    assert j.verdict == Verdict.PASSED, j.first_failure


@pytest.mark.docker
def test_fork_bomb_is_contained(docker_required):
    code = (
        "import os\n"
        "def f(x):\n"
        "    while True:\n"
        "        os.fork()\n"
    )
    j, _, elapsed = run("docker", code, per_test_ms=3000)
    assert j.verdict != Verdict.PASSED
    assert elapsed < 30


@pytest.mark.docker
def test_containers_are_removed(docker_required):
    run("docker", "def f(x):\n    while True:\n        pass\n")
    r = subprocess.run(
        ["docker", "ps", "-a", "--filter", "name=mocklc-", "--format", "{{.Names}}"],
        capture_output=True, text=True, timeout=20,
    )
    assert r.stdout.strip() == ""
