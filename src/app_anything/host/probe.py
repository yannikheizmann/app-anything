import os
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from app_anything.host.environment import contract_environment, free_port, new_token
from app_anything.host.health import is_reachable, local_addresses
from app_anything.host.session import HostSession, LaunchPlan
from app_anything.host.shims import browser_opened, write_shims
from app_anything.kernel.catalog import Catalog
from app_anything.kernel.errors import RuntimeProviderError
from app_anything.kernel.events import EventSink, ToolOutput
from app_anything.kernel.jsonvalue import JsonObject
from app_anything.kernel.ports import Ports
from app_anything.project.project import Project
from app_anything.runtimes.provider import LaunchSpec, RuntimeProvider
from app_anything.spec.contract import TOKEN_COOKIE, TOKEN_PARAM

IGNORED_DIRS = (".git", "__pycache__", "node_modules", ".venv", "dist")


@dataclass(frozen=True, slots=True)
class ProbeResult:
    attempted: bool
    started: bool
    ready: bool
    port: int
    health_status: int | None
    bound_external: bool | None
    browser_opened: bool
    token_status: str
    wildcard_cors: bool
    project_writes: tuple[str, ...]
    home_writes: int
    stdout_lines: int
    stderr_tail: tuple[str, ...]
    stop_kind: str
    survivors: tuple[int, ...]
    start_seconds: float
    error: str = ""

    def to_document(self) -> JsonObject:
        return {
            "attempted": self.attempted,
            "started": self.started,
            "ready": self.ready,
            "port": self.port,
            "health_status": self.health_status,
            "bound_external": self.bound_external,
            "browser_opened": self.browser_opened,
            "token_status": self.token_status,
            "wildcard_cors": self.wildcard_cors,
            "project_writes": list(self.project_writes),
            "home_writes": self.home_writes,
            "stdout_lines": self.stdout_lines,
            "stderr_tail": list(self.stderr_tail),
            "stop_kind": self.stop_kind,
            "survivors": list(self.survivors),
            "start_seconds": self.start_seconds,
            "error": self.error,
        }

    def render(self) -> str:
        lines = [
            f"started: {self.started} ready: {self.ready} stop: {self.stop_kind} survivors: {len(self.survivors)}",
            f"health: {self.health_status} external: {self.bound_external} token: {self.token_status} "
            f"browser: {self.browser_opened} wildcard-cors: {self.wildcard_cors}",
            f"writes: project={len(self.project_writes)} home={self.home_writes} stdout-lines={self.stdout_lines}",
        ]
        if self.error:
            lines.append(f"error: {self.error}")
        return "\n".join(lines)


def probe_backend(
    project: Project,
    catalog: Catalog,
    ports: Ports,
    events: EventSink,
) -> ProbeResult:
    backend = project.manifest.backend
    if backend is None:
        return ProbeResult(
            False,
            False,
            False,
            0,
            None,
            None,
            False,
            "absent",
            False,
            (),
            0,
            0,
            (),
            "none",
            (),
            0.0,
        )
    work = Path(tempfile.mkdtemp(prefix="app-anything-probe-"))
    try:
        return _run_probe(project, catalog, ports, events, work)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _sandboxed_environment(home: Path, bin_dir: Path, work: Path) -> dict[str, str]:
    env = dict(os.environ)
    env["HOME"] = str(home)
    # why: expanduser("~") on windows resolves USERPROFILE, not HOME, so the
    # why: sandbox must own both or home-write detection sees nothing
    env["USERPROFILE"] = str(home)
    env["XDG_CONFIG_HOME"] = str(home / ".config")
    env["XDG_CACHE_HOME"] = str(home / ".cache")
    env["XDG_DATA_HOME"] = str(home / ".local" / "share")
    env["TMPDIR"] = str(work / "tmp")
    (work / "tmp").mkdir(exist_ok=True)
    env["PATH"] = str(bin_dir) + os.pathsep + env.get("PATH", "")
    env["BROWSER"] = str(bin_dir / "browser")
    return env


def _run_probe(
    project: Project,
    catalog: Catalog,
    ports: Ports,
    events: EventSink,
    work: Path,
) -> ProbeResult:
    backend = project.manifest.backend
    assert backend is not None
    snapshot = work / "project"
    shutil.copytree(project.root, snapshot, ignore=shutil.ignore_patterns(*IGNORED_DIRS))
    data_dir = work / "data"
    home = work / "home"
    bin_dir = work / "bin"
    for directory in (data_dir, home):
        directory.mkdir(parents=True, exist_ok=True)
    _shim_dir, browser_log = write_shims(bin_dir)

    port = free_port()
    token = new_token()
    spec = launch_spec_for(catalog, project)
    env = _sandboxed_environment(home, bin_dir, work)
    env.update(spec.env or {})
    env.update(contract_environment(project.manifest, port, data_dir, token, os.getpid()))

    plan = LaunchPlan(
        argv=spec.argv,
        cwd=snapshot if spec.cwd is None or spec.cwd == project.root else spec.cwd,
        env=env,
        port=port,
        health_path=str(backend.health),
        start_timeout=backend.start_timeout,
        stop_timeout=backend.stop_timeout,
    )

    before_project = _listing(snapshot)
    before_home = _listing(home)

    session = HostSession(plan, ports, events)
    started = session.start()
    result = _measure(session, ports, events, port, token, str(backend.health), started)
    session.stop()

    project_writes = tuple(sorted(set(_listing(snapshot)) - set(before_project)))
    home_writes = len(set(_listing(home)) - set(before_home))
    report = session.report()
    session.cleanup()
    stdout, _stderr = session.output()
    error = ""
    try:
        stdout.decode("utf-8")
    except UnicodeDecodeError:
        error = "backend wrote non-utf8 bytes to stdout"
    health_status = result.get("health_status")
    bound_external = result.get("bound_external")
    return ProbeResult(
        attempted=True,
        started=started,
        ready=report.ready,
        port=port,
        health_status=health_status if isinstance(health_status, int) else None,
        bound_external=bound_external if isinstance(bound_external, bool) else None,
        browser_opened=browser_opened(browser_log),
        token_status=str(result.get("token_status", "absent")),
        wildcard_cors=bool(result.get("wildcard_cors", False)),
        project_writes=project_writes,
        home_writes=home_writes,
        stdout_lines=report.stdout_lines,
        stderr_tail=report.stderr_tail,
        stop_kind=report.stop_kind,
        survivors=report.survivors,
        start_seconds=report.start_seconds,
        error=error,
    )


def _measure(
    session: HostSession,
    ports: Ports,
    events: EventSink,
    port: int,
    token: str,
    health_path: str,
    started: bool,
) -> dict[str, object]:
    if not started:
        return {"bound_external": None}
    base = f"http://127.0.0.1:{port}"
    health_status: int | None = None
    token_status = "absent"
    wildcard_cors = False
    try:
        response = ports.http.get(f"{base}{health_path}", timeout=2.0)
        health_status = response.status
        allow_origin = ""
        for key, value in response.headers.items():
            if key.lower() == "access-control-allow-origin":
                allow_origin = value
        wildcard_cors = allow_origin == "*"
        if response.status in (401, 403):
            token_status = "enforced"
        else:
            handshake = ports.http.get(f"{base}/?{TOKEN_PARAM}={token}", timeout=2.0)
            headers = {key.lower(): value for key, value in handshake.headers.items()}
            cookie = headers.get("set-cookie", "")
            if TOKEN_COOKIE in cookie:
                token_status = "handshake"
    except (ConnectionError, OSError) as error:
        events.emit(ToolOutput("probe", str(error)))
    addresses = local_addresses()
    external = (
        any(is_reachable(f"http://{address}:{port}{health_path}", ports.http) for address in addresses)
        if addresses
        else None
    )
    return {
        "health_status": health_status,
        "token_status": token_status,
        "wildcard_cors": wildcard_cors,
        "bound_external": external,
    }


def launch_spec_for(catalog: Catalog, project: Project) -> LaunchSpec:
    backend = project.manifest.backend
    assert backend is not None
    for contribution in catalog.runtimes:
        provider = cast(RuntimeProvider, contribution.obj)
        if contribution.key == backend.runtime.name:
            return provider.host_launch(project, backend)
    raise RuntimeProviderError(f"no runtime provider for {backend.runtime.name!r}")


def _listing(root: Path) -> dict[str, tuple[int, float]]:
    listing: dict[str, tuple[int, float]] = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            stat = path.stat()
            listing[path.relative_to(root).as_posix()] = (stat.st_size, stat.st_mtime)
    return listing


__all__ = ["ProbeResult", "probe_backend"]
