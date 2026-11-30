import ctypes
import subprocess
from collections.abc import Mapping
from pathlib import Path

from app_anything.host.process.posix import DrainedProcessHandle
from app_anything.kernel.ports import ProcessHandle, ProcessLauncher

# why: this module is imported only on Windows; its Windows-only ctypes and subprocess
# why: attributes are excluded from cross-platform type checking in pyproject.toml


class WindowsHandle(DrainedProcessHandle):
    def __init__(self, process: subprocess.Popen, job: int | None) -> None:
        super().__init__(process, "windows")
        self._job = job

    def terminate_tree(self) -> None:
        self._terminate_descendants()
        self._process.terminate()

    def kill_tree(self) -> None:
        self._process.kill()

    def alive_members(self) -> tuple[int, ...]:
        if self._job is None:
            return super().alive_members()
        count = ctypes.c_ulong()
        if _query_information(self._job, 3, ctypes.byref(count), ctypes.sizeof(count)):
            return tuple(range(count.value))
        return ()

    def _terminate_descendants(self) -> None:
        if self._job is None:
            return
        ctypes.windll.kernel32.TerminateJobObject(self._job, 1)


def _query_information(job: int, info_class: int, buffer: object, length: int) -> bool:
    return bool(ctypes.windll.kernel32.QueryInformationJobObject(job, info_class, buffer, length, None))


class WindowsLauncher(ProcessLauncher):
    def spawn(
        self,
        argv: tuple[str, ...],
        env: Mapping[str, str],
        cwd: Path,
        stdin_pipe: bool,
    ) -> ProcessHandle:
        process = subprocess.Popen(
            argv,
            cwd=cwd,
            env=dict(env),
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
            stdin=subprocess.PIPE if stdin_pipe else subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        job = _create_job_with_kill_on_close()
        if job is not None:
            kernel32 = ctypes.windll.kernel32
            handle = kernel32.OpenProcess(0x1FFFFF, False, process.pid)
            kernel32.AssignProcessToJobObject(job, handle)
            kernel32.CloseHandle(handle)
        return WindowsHandle(process, job)


def _create_job_with_kill_on_close() -> int | None:
    try:
        kernel32 = ctypes.windll.kernel32
        job = kernel32.CreateJobObjectW(None, None)
        info = ctypes.c_ulong(0x2000)
        # why: JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE keeps grandchildren from surviving the app (https://learn.microsoft.com/windows/win32/api/winnt/ns-winnt-jobobject_extended_limit_information)
        kernel32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info))
        return int(job)
    except AttributeError:
        return None


__all__ = ["WindowsHandle", "WindowsLauncher"]
