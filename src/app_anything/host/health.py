import socket
from dataclasses import dataclass

from app_anything.kernel.events import (
    EventSink,
    HealthPolled,
)
from app_anything.kernel.ports import Clock, HttpProbe


@dataclass(frozen=True, slots=True)
class HealthOutcome:
    ok: bool
    status: int | None
    attempts: int
    error: str | None = None


def poll_health(
    url: str,
    http: HttpProbe,
    clock: Clock,
    events: EventSink,
    *,
    timeout: float,
    interval: float = 0.25,
) -> HealthOutcome:
    deadline = clock.monotonic() + timeout
    attempt = 0
    while clock.monotonic() < deadline:
        attempt += 1
        try:
            # why: a freshly spawned backend on a loaded machine (a shared CI
            # why: runner) can take hundreds of milliseconds to accept and
            # why: answer; the window deadline, not the attempt timeout, is
            # why: the real start budget
            response = http.get(url, timeout=max(interval, 2.0))
        except (ConnectionError, OSError) as error:
            events.emit(HealthPolled(attempt, None, str(error)))
            clock.sleep(interval)
            continue
        events.emit(HealthPolled(attempt, response.status, None))
        if 200 <= response.status < 300:
            return HealthOutcome(True, response.status, attempt)
        clock.sleep(interval)
    return HealthOutcome(False, None, attempt, "start timeout exceeded")


def is_reachable(url: str, http: HttpProbe, timeout: float = 1.0) -> bool:
    try:
        response = http.get(url, timeout=timeout)
    except (ConnectionError, OSError):
        return False
    return response.status > 0


def local_addresses() -> tuple[str, ...]:
    addresses: set[str] = set()
    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
            candidate = info[4][0]
            if isinstance(candidate, str) and candidate not in ("127.0.0.1", "0.0.0.0"):
                addresses.add(candidate)
    except OSError:
        return ()
    return tuple(sorted(addresses))


__all__ = ["HealthOutcome", "is_reachable", "local_addresses", "poll_health"]
