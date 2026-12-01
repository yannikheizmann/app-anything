import sys
from dataclasses import dataclass
from pathlib import Path

from app_anything.host.health import poll_health
from app_anything.host.states import SessionState, Trigger, transition
from app_anything.kernel.events import (
    BackendExited,
    BackendReady,
    BackendSpawned,
    EventSink,
    StepFinished,
    StepStarted,
)
from app_anything.kernel.ports import Ports, ProcessHandle

RESTART_DELAYS: tuple[float, ...] = (1.0, 2.0, 5.0, 5.0, 5.0)
HEALTH_INTERVAL = 0.25


@dataclass(frozen=True, slots=True)
class LaunchPlan:
    argv: tuple[str, ...]
    cwd: Path
    env: dict[str, str]
    port: int
    health_path: str
    start_timeout: float
    stop_timeout: float


@dataclass(frozen=True, slots=True)
class SessionReport:
    state: SessionState
    started: bool
    ready: bool
    url: str | None
    start_seconds: float
    exit_code: int | None
    stop_kind: str
    survivors: tuple[int, ...]
    stdout_lines: int
    stderr_tail: tuple[str, ...]
    restarts: int = 0


class HostSession:
    def __init__(self, plan: LaunchPlan, ports: Ports, events: EventSink, *, restarts: bool = False) -> None:
        self.plan = plan
        self._ports = ports
        self._events = events
        self._restarts_enabled = restarts
        self._state = SessionState.PREPARED
        self._handle: ProcessHandle | None = None
        self._started_at = 0.0
        self._ready_seconds = 0.0
        self._exit_code: int | None = None
        self._stop_kind = "none"
        self._restart_count = 0

    @property
    def state(self) -> SessionState:
        return self._state

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.plan.port}"

    def start(self) -> bool:
        self._spawn()
        self._state = transition(self._state, Trigger.SPAWN)
        self._started_at = self._ports.clock.monotonic()
        outcome = poll_health(
            f"{self.url}{self.plan.health_path}",
            self._ports.http,
            self._ports.clock,
            self._events,
            timeout=self.plan.start_timeout,
            interval=HEALTH_INTERVAL,
        )
        if outcome.ok:
            self._ready_seconds = self._ports.clock.monotonic() - self._started_at
            self._state = transition(self._state, Trigger.HEALTH_OK)
            self._events.emit(BackendReady(self.url, self._ready_seconds))
            return True
        if self._handle is not None and self._handle.wait(0) is not None:
            self._exit_code = self._handle.wait(0)
            self._events.emit(BackendExited(self._exit_code, self._ports.clock.monotonic() - self._started_at))
        self._state = transition(self._state, Trigger.START_TIMEOUT)
        self._cleanup_tree()
        return False

    def stop(self) -> SessionReport:
        if self._state is SessionState.READY:
            self._state = transition(self._state, Trigger.STOP)
        if self._handle is None:
            return self.report()
        handle = self._handle
        handle.stdin_close()
        self._exit_code = handle.wait(self.plan.stop_timeout)
        if self._exit_code is None:
            handle.terminate_tree()
            self._exit_code = handle.wait(self.plan.stop_timeout)
            # why: windows has no polite stop; terminate_tree is an
            # why: unconditional TerminateProcess, which is a hard kill and
            # why: must be reported as one or rule AA205 goes blind there
            self._stop_kind = "killed" if sys.platform == "win32" else "terminated"
        if self._exit_code is None:
            handle.kill_tree()
            handle.wait(5.0)
            self._stop_kind = "killed"
            self._state = transition(self._state, Trigger.GRACE_ELAPSED)
        else:
            # why: clean means no hard kill was needed; rule AA205 accepts a
            # why: backend that leaves on stdin EOF or SIGTERM, so the
            # why: intermediate terminate label collapses into clean
            self._stop_kind = self._stop_kind if self._stop_kind == "killed" else "clean"
            if self._state is SessionState.STOPPING:
                self._state = SessionState.STOPPED
        if self._stop_kind == "clean" and self._state not in (
            SessionState.STOPPED,
            SessionState.FAILED,
        ):
            self._state = SessionState.STOPPED
        self._events.emit(BackendExited(self._exit_code, self._ports.clock.monotonic() - self._started_at))
        return self.report()

    def report(self) -> SessionReport:
        handle = self._handle
        _stdout, stderr = handle.output() if handle is not None else (b"", b"")
        tail = tuple(stderr.decode("utf-8", errors="replace").splitlines()[-20:])
        return SessionReport(
            state=self._state,
            started=handle is not None,
            ready=self._ready_seconds > 0,
            url=self.url if self._ready_seconds > 0 else None,
            start_seconds=self._ready_seconds,
            exit_code=self._exit_code,
            stop_kind=self._stop_kind,
            survivors=handle.alive_members() if handle is not None else (),
            stdout_lines=handle.stdout_lines() if handle is not None else 0,
            stderr_tail=tail,
            restarts=self._restart_count,
        )

    def output(self) -> tuple[bytes, bytes]:
        handle = self._handle
        return handle.output() if handle is not None else (b"", b"")

    def cleanup(self) -> None:
        if self._handle is not None:
            self._handle.kill_tree()

    def _spawn(self) -> None:
        self._events.emit(StepStarted("backend"))
        handle = self._ports.launcher.spawn(
            self.plan.argv,
            self.plan.env,
            self.plan.cwd,
            stdin_pipe=True,
        )
        self._handle = handle
        self._events.emit(BackendSpawned(self.plan.argv, handle.pid))
        self._events.emit(StepFinished("backend", 0.0))

    def _cleanup_tree(self) -> None:
        if self._handle is None:
            return
        self._handle.terminate_tree()
        self._handle.kill_tree()


__all__ = ["RESTART_DELAYS", "HostSession", "LaunchPlan", "SessionReport"]
