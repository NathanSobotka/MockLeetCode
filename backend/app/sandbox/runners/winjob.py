"""Windows Job Object wrapper used by the local sandbox.

A job applies limits to every process inside it:
  * per-process committed memory cap (allocations past it fail -> MemoryError)
  * at most 1 active process (no child processes, so no fork bombs)
  * kill everything when the job handle closes
  * no Windows Error Reporting dialog if the process crashes
"""
from __future__ import annotations

import sys

if sys.platform != "win32":  # pragma: no cover - import guard
    raise ImportError("winjob is Windows-only")

import win32api
import win32con
import win32job


class Job:
    def __init__(self, memory_bytes: int, max_processes: int = 1, cpu_seconds: float | None = None):
        self.memory_bytes = memory_bytes
        self.handle = win32job.CreateJobObject(None, "")
        info = win32job.QueryInformationJobObject(
            self.handle, win32job.JobObjectExtendedLimitInformation
        )
        flags = (
            win32job.JOB_OBJECT_LIMIT_PROCESS_MEMORY
            | win32job.JOB_OBJECT_LIMIT_ACTIVE_PROCESS
            | win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            | win32job.JOB_OBJECT_LIMIT_DIE_ON_UNHANDLED_EXCEPTION
        )
        info["ProcessMemoryLimit"] = memory_bytes
        info["BasicLimitInformation"]["ActiveProcessLimit"] = max_processes
        if cpu_seconds is not None:
            flags |= win32job.JOB_OBJECT_LIMIT_JOB_TIME
            # 100-nanosecond units
            info["BasicLimitInformation"]["PerJobUserTimeLimit"] = int(cpu_seconds * 10_000_000)
        info["BasicLimitInformation"]["LimitFlags"] = flags
        win32job.SetInformationJobObject(
            self.handle, win32job.JobObjectExtendedLimitInformation, info
        )

    def assign(self, pid: int) -> None:
        access = win32con.PROCESS_SET_QUOTA | win32con.PROCESS_TERMINATE
        proc_handle = win32api.OpenProcess(access, False, pid)
        try:
            win32job.AssignProcessToJobObject(self.handle, proc_handle)
        finally:
            win32api.CloseHandle(proc_handle)

    def peak_process_memory(self) -> int:
        info = win32job.QueryInformationJobObject(
            self.handle, win32job.JobObjectExtendedLimitInformation
        )
        return int(info["PeakProcessMemoryUsed"])

    def terminate(self, exit_code: int = 1) -> None:
        try:
            win32job.TerminateJobObject(self.handle, exit_code)
        except Exception:  # noqa: BLE001 - already gone
            pass

    def close(self) -> None:
        if self.handle is not None:
            try:
                win32api.CloseHandle(self.handle)
            finally:
                self.handle = None
