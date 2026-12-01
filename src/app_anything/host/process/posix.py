import os
import signal
import subprocess
import threading
from collections.abc import Mapping
from pathlib import Path
from typing import IO

from app_anything.kernel.ports import ProcessHandle, ProcessLauncher


class DrainedProcessHandle(ProcessHandle):
    def __init__(self, process: subprocess.Popen[bytes], launcher_kind: str) -> None:
        self._process = process
        self._launcher_kind = launcher_kind
        self._stdout = bytearray()
        self._stderr = bytearray()
        self._lock = threading.Lock()
        self._threads = [
            threading.Thread(target=self._drain, args=(process.stdout, self._stdout), daemon=True),
            threading.Thread(target=self._drain, args=(process.stderr, self._stderr), daemon=True),
        ]
        for thread in self._threads:
            thread.start()

    @property
    def pid(self) -> int:
        return int(self._process.pid)

    def _drain(self, stream: IO[bytes] | None, sink: bytearray) -> None:
        if stream is None:
            return
        while True:
            chunk = stream.read(1 << 14)
            if not chunk:
                break
            with self._lock:
                sink.extend(chunk)

    def output(self) -> tuple[bytes, bytes]:
        # why: the process has exited, but the drain threads may still be
        # why: copying the last chunks out of the pipes; reading without
        # why: waiting loses the tail and races the stdout rules (AA207)
        for thread in self._threads:
            thread.join(5.0)
        with self._lock:
            return bytes(self._stdout), bytes(self._stderr)

    def stdout_lines(self) -> int:
        with self._lock:
            return self._stdout.count(b"\n")

    def wait(self, timeout: float) -> int | None:
        try:
            return self._process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            return None

    def stdin_close(self) -> None:
        if self._process.stdin is not None and not self._process.stdin.closed:
            self._process.stdin.close()

    def alive_members(self) -> tuple[int, ...]:
        return (self._process.pid,) if self._process.poll() is None else ()

    def terminate_tree(self) -> None:
        raise NotImplementedError

    def kill_tree(self) -> None:
        raise NotImplementedError


class PosixHandle(DrainedProcessHandle):
    def _signal_group(self, sig: int) -> None:
        try:
            os.killpg(self._process.pid, sig)
        except (ProcessLookupError, PermissionError):
            self._process.send_signal(sig)

    def terminate_tree(self) -> None:
        self._signal_group(signal.SIGTERM)

    def kill_tree(self) -> None:
        self._signal_group(signal.SIGKILL)

    def alive_members(self) -> tuple[int, ...]:
        try:
            os.killpg(self._process.pid, 0)
            return (self._process.pid,)
        except ProcessLookupError:
            return ()
        except PermissionError:
            return (self._process.pid,)


class PosixLauncher(ProcessLauncher):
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
            start_new_session=True,
            stdin=subprocess.PIPE if stdin_pipe else subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        return PosixHandle(process, "posix")


def launcher_for(platform: str) -> ProcessLauncher:
    if platform == "win32":
        from app_anything.host.process.windows import WindowsLauncher

        return WindowsLauncher()
    return PosixLauncher()


__all__ = ["DrainedProcessHandle", "PosixHandle", "PosixLauncher", "launcher_for"]
