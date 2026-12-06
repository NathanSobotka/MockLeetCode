"""A real MockLeetCode server for black-box requirement tests.

Black box means these tests know the app only from the outside: they start the server as a
separate process (scripts/e2e_server.py --demo) and talk to it over HTTP with httpx. Nothing from
`app` is imported, so they test what a user (or the frontend) actually gets, including routing,
serialization, the sandbox processes and the database, exactly as deployed.

--demo copies the problem content from data/app.db (read only) into a throwaway database with
none of your activity, and runs with SANDBOX_MODE=local and the offline fake AI (no key, no
network, nothing billed). Your practice data is never written.

Each pytest-xdist worker gets its own server on its own port (8140 + worker number), so tests in
different workers never share state. `api_no_ai` is a second server without any AI configured
(8160 + worker), for the "works without AI" requirement. Inside one worker tests do share a server, so every test
uses its own problems and only asserts on what it did itself.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest

BACKEND = Path(__file__).resolve().parents[2]
REAL_DB = BACKEND.parent / "data" / "app.db"


def _server(port: int, *flags: str):
    """Start scripts/e2e_server.py --demo on `port`, yield an httpx client for it, stop it after."""
    if not REAL_DB.exists():
        pytest.skip("black-box tests copy content from data/app.db, which doesn't exist yet")
    log = open(BACKEND.parent / ".validation" / f"blackbox-server-{port}.log", "w") if (BACKEND.parent / ".validation").is_dir()         else subprocess.DEVNULL
    proc = subprocess.Popen([sys.executable, "scripts/e2e_server.py", "--port", str(port), "--demo", *flags],
                            cwd=BACKEND, stdout=log, stderr=subprocess.STDOUT)
    client = httpx.Client(base_url=f"http://127.0.0.1:{port}/api", timeout=60)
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


def _worker() -> int:
    return int(os.environ.get("PYTEST_XDIST_WORKER", "gw0").removeprefix("gw") or 0)


@pytest.fixture(scope="session")
def api() -> Iterator[httpx.Client]:
    """The app with the offline fake AI: port 8140 + worker."""
    yield from _server(8140 + _worker())


@pytest.fixture(scope="session")
def api_no_ai() -> Iterator[httpx.Client]:
    """The app with NO AI set up (--no-ai): port 8160 + worker. Started only by tests that ask for it."""
    yield from _server(8160 + _worker(), "--no-ai")
