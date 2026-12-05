"""A real MockLeetCode server for black-box requirement tests.

Black box means these tests know the app only from the outside: they start the server as a
separate process (scripts/e2e_server.py --demo) and talk to it over HTTP with httpx. Nothing from
`app` is imported, so they test what a user (or the frontend) actually gets, including routing,
serialization, the sandbox processes and the database, exactly as deployed.

--demo copies the problem content from data/app.db (read only) into a throwaway database with
none of your activity, and runs with SANDBOX_MODE=local and the offline fake AI (no key, no
network, nothing billed). Your practice data is never written.

Each pytest-xdist worker gets its own server on its own port (8140 + worker number), so tests in
different workers never share state. Inside one worker tests do share a server, so every test
uses its own problems and only asserts on what it did itself.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

BACKEND = Path(__file__).resolve().parents[2]
REAL_DB = BACKEND.parent / "data" / "app.db"


@pytest.fixture(scope="session")
def api() -> httpx.Client:
    if not REAL_DB.exists():
        pytest.skip("black-box tests copy content from data/app.db, which doesn't exist yet")
    worker = os.environ.get("PYTEST_XDIST_WORKER", "gw0")
    port = 8140 + int(worker.removeprefix("gw") or 0)
    log = open(BACKEND.parent / ".validation" / f"blackbox-server-{port}.log", "w") if (BACKEND.parent / ".validation").is_dir() \
        else subprocess.DEVNULL
    proc = subprocess.Popen([sys.executable, "scripts/e2e_server.py", "--port", str(port), "--demo"],
                            cwd=BACKEND, stdout=log, stderr=subprocess.STDOUT)
    base = f"http://127.0.0.1:{port}/api"
    client = httpx.Client(base_url=base, timeout=60)
    try:
        deadline = time.time() + 240
        while True:
            if proc.poll() is not None:
                pytest.fail(f"the black-box server exited early (code {proc.returncode})")
            try:
                if client.get("/meta").status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            if time.time() > deadline:
                pytest.fail("the black-box server did not start within 4 minutes")
            time.sleep(1)
        yield client
    finally:
        client.close()
        proc.terminate()
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()
