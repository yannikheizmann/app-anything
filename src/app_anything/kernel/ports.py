import os
import shutil
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Mapping
from dataclasses import dataclass
from http.client import HTTPMessage
from pathlib import Path
from typing import IO, Protocol, runtime_checkable


@dataclass(frozen=True, slots=True)
class ProbeResponse:
    status: int
    headers: Mapping[str, str]
    body: bytes


@runtime_checkable
class ProcessHandle(Protocol):
    @property
    def pid(self) -> int: ...

    def stdin_close(self) -> None: ...

    def terminate_tree(self) -> None: ...

    def kill_tree(self) -> None: ...

    def alive_members(self) -> tuple[int, ...]: ...

    def wait(self, timeout: float) -> int | None: ...

    def output(self) -> tuple[bytes, bytes]: ...

    def stdout_lines(self) -> int: ...


@runtime_checkable
class ProcessLauncher(Protocol):
    def spawn(
        self,
        argv: tuple[str, ...],
        env: Mapping[str, str],
        cwd: Path,
        stdin_pipe: bool,
    ) -> ProcessHandle: ...


@runtime_checkable
class HttpProbe(Protocol):
    def get(self, url: str, *, timeout: float) -> ProbeResponse: ...


@runtime_checkable
class Clock(Protocol):
    def monotonic(self) -> float: ...

    def sleep(self, seconds: float) -> None: ...


@runtime_checkable
class Environment(Protocol):
    def getenv(self, name: str, default: str | None = None) -> str | None: ...

    def platform(self) -> str: ...

    def which(self, name: str) -> str | None: ...


class MonotonicClock:
    def monotonic(self) -> float:
        return time.monotonic()

    def sleep(self, seconds: float) -> None:
        time.sleep(seconds)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: IO[bytes],
        code: int,
        msg: str,
        headers: HTTPMessage,
        newurl: str,
    ) -> urllib.request.Request | None:
        return None


# why: health and handshake polls only ever target loopback; a system or
# why: environment proxy (macos runner images consult the system scope via
# why: _scproxy) would intercept them and every probe would fail
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect)


class UrllibHttpProbe:
    def get(self, url: str, *, timeout: float) -> ProbeResponse:
        request = urllib.request.Request(url, method="GET")
        try:
            with _OPENER.open(request, timeout=timeout) as response:
                return ProbeResponse(response.status, dict(response.headers.items()), response.read())
        except urllib.error.HTTPError as error:
            return ProbeResponse(error.code, dict(error.headers.items()), error.read())
        except OSError as error:
            raise ConnectionError(str(error)) from error


class OsEnvironment:
    def getenv(self, name: str, default: str | None = None) -> str | None:
        return os.environ.get(name, default)

    def platform(self) -> str:
        return sys.platform

    def which(self, name: str) -> str | None:
        return shutil.which(name)


@dataclass(frozen=True, slots=True)
class Ports:
    launcher: ProcessLauncher
    http: HttpProbe
    clock: Clock
    environment: Environment


def real_ports(launcher: ProcessLauncher) -> Ports:
    return Ports(launcher, UrllibHttpProbe(), MonotonicClock(), OsEnvironment())


__all__ = [
    "Clock",
    "Environment",
    "HttpProbe",
    "MonotonicClock",
    "OsEnvironment",
    "Ports",
    "ProbeResponse",
    "ProcessHandle",
    "ProcessLauncher",
    "UrllibHttpProbe",
    "real_ports",
]
