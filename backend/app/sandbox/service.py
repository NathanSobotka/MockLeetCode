"""Entry point the rest of the app uses to execute code.

    outcome = await execute(RunRequest(...))          # async, concurrency-limited
    outcome = execute_sync(RunRequest(...))           # for CLI / tests
"""
from __future__ import annotations

import asyncio
import threading

from app.config import get_settings
from app.sandbox.runners.base import ProcessSandbox
from app.sandbox.types import RunOutcome, RunRequest

_sync_slots: threading.BoundedSemaphore | None = None
_slots_lock = threading.Lock()


def make_sandbox(mode: str | None = None) -> ProcessSandbox:
    mode = mode or get_settings().sandbox_mode
    if mode == "docker":
        from app.sandbox.runners.docker import DockerSandbox

        return DockerSandbox()
    if mode == "local":
        from app.sandbox.runners.local import LocalSandbox

        return LocalSandbox()
    raise ValueError(f"unknown sandbox mode {mode!r}")


def _slots() -> threading.BoundedSemaphore:
    global _sync_slots
    with _slots_lock:
        if _sync_slots is None:
            _sync_slots = threading.BoundedSemaphore(get_settings().sandbox_max_concurrent)
        return _sync_slots


def execute_sync(req: RunRequest, mode: str | None = None) -> RunOutcome:
    """Run in the configured sandbox. Each call gets a fresh sandbox instance."""
    with _slots():
        return make_sandbox(mode).run(req)


async def execute(req: RunRequest, mode: str | None = None) -> RunOutcome:
    return await asyncio.to_thread(execute_sync, req, mode)
