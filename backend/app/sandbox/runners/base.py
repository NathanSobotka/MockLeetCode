"""Shared machinery for subprocess-based sandboxes (Docker CLI and local).

Both runners start a child process that runs harness.py, write one JSON
payload to its stdin and read JSON-line events from its stdout. A host-side
watchdog enforces the time limits, so a hung or malicious program can never
block the server:

  * before "ready": the harness must load within limits.startup_ms
  * after  "ready": every test must report within per_test_ms + GRACE_MS

The watchdog also caps the total bytes read from the child's stdout.
"""
from __future__ import annotations

import json
import queue
import secrets
import subprocess
import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.sandbox.types import RunOutcome, RunRequest, TestOutcome

GRACE_MS = 750
STDERR_CAP = 8192


@dataclass
class PostMortem:
    exit_code: int | None
    oom_killed: bool = False
    note: str | None = None


class ProcessSandbox(ABC):
    mode: str = "abstract"

    # --- strategy hooks -----------------------------------------------------
    @abstractmethod
    def start(self, req: RunRequest) -> subprocess.Popen:
        """Start the child with stdin/stdout/stderr pipes. Must not run user code
        before the payload is written (harness blocks reading stdin)."""

    @abstractmethod
    def kill(self) -> None:
        """Forcefully stop the child and everything it spawned."""

    @abstractmethod
    def post_mortem(self, proc: subprocess.Popen) -> PostMortem:
        """Inspect how the run ended (exit code, OOM). Also releases resources."""

    def describe_internal_error(self, stderr: str, exit_code: int | None) -> str | None:
        """Return a message if the failure is the sandbox's fault, not the user's."""
        return None

    # --- shared run loop ----------------------------------------------------
    def run(self, req: RunRequest) -> RunOutcome:
        nonce = secrets.token_hex(16)
        prefix = f"@@{nonce} ".encode()
        payload = json.dumps(
            {
                "nonce": nonce,
                "kind": req.kind,
                "entry": req.entry,
                "code": req.code,
                "signature": req.signature,
                "inputs": req.inputs,
                "print_limit": req.limits.print_limit_bytes,
            }
        ).encode("utf-8")

        outcome = RunOutcome(tests=[], mode=self.mode)
        started = time.perf_counter()
        try:
            proc = self.start(req)
        except FileNotFoundError as exc:
            outcome.internal_error = f"Sandbox could not start: {exc}"
            return outcome

        events: queue.Queue = queue.Queue()
        stderr_buf = bytearray()
        overflow = threading.Event()

        def read_stdout() -> None:
            total = 0
            pending = b""
            assert proc.stdout is not None
            while True:
                chunk = proc.stdout.read1(65536) if hasattr(proc.stdout, "read1") else proc.stdout.read(65536)
                if not chunk:
                    break
                total += len(chunk)
                if total > req.limits.stream_limit_bytes:
                    overflow.set()
                    events.put(("overflow", None))
                    return
                pending += chunk
                *lines, pending = pending.split(b"\n")
                for line in lines:
                    if line.startswith(prefix):
                        try:
                            events.put(("event", json.loads(line[len(prefix):])))
                        except ValueError:
                            pass  # garbage that happened to carry the prefix
                    # Lines without the nonce are raw writes by user code: ignored.
            if pending.startswith(prefix):
                try:
                    events.put(("event", json.loads(pending[len(prefix):])))
                except ValueError:
                    pass
            events.put(("eof", None))

        def read_stderr() -> None:
            assert proc.stderr is not None
            while True:
                chunk = proc.stderr.read(4096)
                if not chunk:
                    break
                if len(stderr_buf) < STDERR_CAP:
                    stderr_buf.extend(chunk[: STDERR_CAP - len(stderr_buf)])

        def write_stdin() -> None:
            try:
                assert proc.stdin is not None
                proc.stdin.write(payload)
                proc.stdin.close()
            except (BrokenPipeError, OSError):
                pass

        threads = [
            threading.Thread(target=read_stdout, daemon=True),
            threading.Thread(target=read_stderr, daemon=True),
            threading.Thread(target=write_stdin, daemon=True),
        ]
        for t in threads:
            t.start()

        ready = False
        finished = False
        deadline = time.monotonic() + req.limits.startup_ms / 1000.0
        per_test_s = (req.limits.per_test_ms + GRACE_MS) / 1000.0

        while True:
            timeout = deadline - time.monotonic()
            if timeout <= 0:
                if ready:
                    outcome.timed_out = True
                else:
                    outcome.crashed = "Sandbox did not start in time"
                    outcome.timed_out = True
                self.kill()
                break
            try:
                kind, data = events.get(timeout=timeout)
            except queue.Empty:
                continue
            if kind == "overflow":
                outcome.output_overflow = True
                self.kill()
                break
            if kind == "eof":
                break
            etype = data.get("type")
            if etype == "ready":
                ready = True
                deadline = time.monotonic() + per_test_s
            elif etype == "load_error":
                outcome.load_error = data.get("error") or "Failed to load code"
                if data.get("memory"):
                    outcome.oom_killed = True
            elif etype == "result":
                outcome.tests.append(
                    TestOutcome(
                        index=int(data.get("i", len(outcome.tests))),
                        status=str(data.get("status", "error")),
                        value=data.get("value"),
                        stdout=str(data.get("stdout") or ""),
                        error=data.get("error"),
                        ms=data.get("ms"),
                    )
                )
                deadline = time.monotonic() + per_test_s
            elif etype == "done":
                finished = True
                deadline = time.monotonic() + 5.0  # just wait for EOF/exit now

        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.kill()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
        for t in threads:
            t.join(timeout=2)

        pm = self.post_mortem(proc)
        outcome.wall_ms = round((time.perf_counter() - started) * 1000.0, 1)
        stderr = stderr_buf.decode("utf-8", "replace")

        if pm.oom_killed:
            outcome.oom_killed = True
        if not finished and outcome.load_error is None and not outcome.timed_out and not outcome.output_overflow:
            internal = self.describe_internal_error(stderr, pm.exit_code)
            if internal and not ready:
                outcome.internal_error = internal
            elif not outcome.oom_killed:
                detail = pm.note or (f"exit code {pm.exit_code}" if pm.exit_code is not None else "killed")
                outcome.crashed = f"Process ended unexpectedly ({detail})"
        return outcome
