"""Local fallback sandbox: harness in a subprocess with OS resource limits.

NOT isolated: no network block and no filesystem protection. It limits time
(host watchdog), memory and child processes only. Use Docker mode for real
isolation.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile

from app.sandbox.languages import get_language
from app.sandbox.runners.base import PostMortem, ProcessSandbox
from app.sandbox.types import RunRequest

IS_WINDOWS = sys.platform == "win32"


def _python_executable() -> str:
    # In a Windows venv, sys.executable is a launcher that spawns the real
    # interpreter as a child, which the 1-process job limit would block.
    return getattr(sys, "_base_executable", None) or sys.executable


class LocalSandbox(ProcessSandbox):
    mode = "local"

    def __init__(self) -> None:
        self._job = None
        self._proc: subprocess.Popen | None = None
        self._tmpdir: str | None = None
        self._memory_bytes = 0

    def start(self, req: RunRequest) -> subprocess.Popen:
        lang = get_language(req.language)
        if lang.local_command is None:
            raise FileNotFoundError(f"local mode does not support {req.language}")
        self._tmpdir = tempfile.mkdtemp(prefix="mocklc-run-")
        self._memory_bytes = req.limits.memory_mb * 1024 * 1024
        cmd = [part.replace("{python}", _python_executable()) for part in lang.local_command]

        # Minimal environment: no API keys or other secrets reach user code.
        env = {"PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0"}
        if IS_WINDOWS:
            for key in ("SYSTEMROOT", "WINDIR"):
                if key in os.environ:
                    env[key] = os.environ[key]
            env["TEMP"] = env["TMP"] = self._tmpdir

        kwargs: dict = dict(
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=self._tmpdir,
            env=env,
        )
        if IS_WINDOWS:
            from app.sandbox.runners.winjob import Job

            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
            self._job = Job(memory_bytes=self._memory_bytes, max_processes=1)
            proc = subprocess.Popen(cmd, **kwargs)
            # The harness blocks on stdin, so no user code runs before this.
            try:
                self._job.assign(proc.pid)
            except Exception:
                proc.kill()
                raise
        else:
            mem = self._memory_bytes

            def limit() -> None:  # runs in the child before exec
                import resource

                resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
                resource.setrlimit(resource.RLIMIT_NPROC, (64, 64))
                resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))

            kwargs["preexec_fn"] = limit
            kwargs["start_new_session"] = True
            proc = subprocess.Popen(cmd, **kwargs)
        self._proc = proc
        return proc

    def kill(self) -> None:
        if self._job is not None:
            self._job.terminate()
        elif self._proc is not None:
            try:
                os.killpg(self._proc.pid, 9)  # type: ignore[attr-defined]
            except Exception:  # noqa: BLE001
                self._proc.kill()

    def post_mortem(self, proc: subprocess.Popen) -> PostMortem:
        try:
            oom = False
            if self._job is not None:
                # Close to the cap means an allocation was refused.
                oom = self._job.peak_process_memory() >= self._memory_bytes * 0.97
            return PostMortem(exit_code=proc.returncode, oom_killed=oom)
        finally:
            if self._job is not None:
                self._job.close()
                self._job = None
            if self._tmpdir:
                shutil.rmtree(self._tmpdir, ignore_errors=True)
                self._tmpdir = None

    def describe_internal_error(self, stderr: str, exit_code: int | None) -> str | None:
        if stderr.strip():
            return f"Local sandbox failed: {stderr.strip()[-500:]}"
        return None
