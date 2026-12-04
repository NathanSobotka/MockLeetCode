"""Docker sandbox: one short-lived, locked-down container per run.

Uses the docker CLI (works the same on Windows named pipes and Linux sockets)
with stdin piped in, so no host directory is ever mounted into the container.
"""
from __future__ import annotations

import shutil
import subprocess
import uuid

from app.config import get_settings
from app.sandbox.languages import get_language
from app.sandbox.runners.base import PostMortem, ProcessSandbox
from app.sandbox.types import RunRequest

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def docker_available() -> bool:
    if shutil.which("docker") is None:
        return False
    try:
        r = subprocess.run(
            ["docker", "info", "--format", "{{.ServerVersion}}"],
            capture_output=True,
            timeout=15,
            creationflags=_NO_WINDOW,
        )
        return r.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def image_exists(image: str) -> bool:
    try:
        r = subprocess.run(
            ["docker", "image", "inspect", image],
            capture_output=True,
            timeout=15,
            creationflags=_NO_WINDOW,
        )
        return r.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def build_run_args(name: str, image: str, req: RunRequest, command: list[str]) -> list[str]:
    mem = f"{req.limits.memory_mb}m"
    return [
        "docker", "run",
        "-i",                                   # stdin carries the payload
        "--name", name,
        "--network", "none",                    # no network at all
        "--memory", mem,
        "--memory-swap", mem,                   # same as --memory: no swap
        "--pids-limit", str(req.limits.max_processes),
        "--cpus", "1",
        "--read-only",                          # root filesystem is read-only
        "--tmpfs", "/tmp:rw,size=16m,noexec,nosuid,nodev",
        "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges",
        "--user", "10001:10001",
        "--ulimit", "nofile=64:64",
        "--ulimit", "fsize=1048576:1048576",    # max 1 MiB per file written
        "--log-driver", "none",                 # nothing persisted in docker logs
        "--env", "PYTHONDONTWRITEBYTECODE=1",
        "--env", "PYTHONIOENCODING=utf-8",
        image,
        *command,
    ]


class DockerSandbox(ProcessSandbox):
    mode = "docker"

    def __init__(self) -> None:
        self._name: str | None = None

    def start(self, req: RunRequest) -> subprocess.Popen:
        lang = get_language(req.language)
        image = lang.docker_image or get_settings().docker_image_python
        self._name = f"mocklc-{uuid.uuid4().hex[:16]}"
        args = build_run_args(self._name, image, req, lang.docker_command)
        return subprocess.Popen(
            args,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=_NO_WINDOW,
        )

    def kill(self) -> None:
        if self._name:
            subprocess.run(
                ["docker", "kill", self._name],
                capture_output=True,
                timeout=20,
                creationflags=_NO_WINDOW,
            )

    def post_mortem(self, proc: subprocess.Popen) -> PostMortem:
        if not self._name:
            return PostMortem(exit_code=proc.returncode)
        try:
            r = subprocess.run(
                ["docker", "inspect", "-f", "{{.State.OOMKilled}} {{.State.ExitCode}}", self._name],
                capture_output=True,
                text=True,
                timeout=20,
                creationflags=_NO_WINDOW,
            )
            oom, code = False, proc.returncode
            if r.returncode == 0:
                parts = r.stdout.strip().split()
                if len(parts) == 2:
                    oom = parts[0].lower() == "true"
                    try:
                        code = int(parts[1])
                    except ValueError:
                        pass
            note = "killed (exit 137)" if code == 137 and not oom else None
            return PostMortem(exit_code=code, oom_killed=oom, note=note)
        finally:
            subprocess.run(
                ["docker", "rm", "-f", self._name],
                capture_output=True,
                timeout=30,
                creationflags=_NO_WINDOW,
            )
            self._name = None

    def describe_internal_error(self, stderr: str, exit_code: int | None) -> str | None:
        text = stderr.strip()
        # `docker run` uses 125 for daemon/config errors, 126/127 for a bad command.
        if exit_code in (125, 126, 127) or "Unable to find image" in text or "error during connect" in text:
            return f"Docker sandbox failed: {text[-500:] or f'exit {exit_code}'}"
        return None
