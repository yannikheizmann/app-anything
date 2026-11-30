import contextlib
import os
import webbrowser
from dataclasses import dataclass, field
from pathlib import Path

from app_anything.host.environment import child_environment, contract_environment, free_port, new_token
from app_anything.host.probe import launch_spec_for
from app_anything.host.session import HostSession, LaunchPlan
from app_anything.host.static import StaticServer
from app_anything.kernel.jsonvalue import JsonValue
from app_anything.operations.base import OperationContext, OperationResult, operation
from app_anything.project.loader import load
from app_anything.project.project import Project
from app_anything.spec.reflect.fields import cli_positional, doc


@dataclass(frozen=True, slots=True)
class DevRequest:
    project: Path = field(default=Path(), metadata=cli_positional(doc("Project root.")))
    no_browser: bool = field(default=False, metadata=doc("Do not open a browser window."))


@operation("dev", "Run the app under the contract and serve it locally", mcp=False)
def run(request: DevRequest, context: OperationContext) -> OperationResult:
    project = load(request.project, context.catalog)
    lines: list[str] = []
    document: dict[str, JsonValue] = {}
    try:
        if project.manifest.backend is not None:
            url = _run_backend(project, request, context, lines)
            document["url"] = url
        else:
            url = _run_static(project, request, lines)
            document["url"] = url
    except KeyboardInterrupt:
        lines.append("dev: interrupted")
    document["lines"] = lines
    return OperationResult(exit_code=0, document=document, text="\n".join(lines))


def _run_backend(project: Project, request: DevRequest, context: OperationContext, lines: list[str]) -> str:
    port = free_port()
    token = new_token()
    data_dir = _data_dir(project)
    backend = project.manifest.backend
    assert backend is not None
    spec = launch_spec_for(context.catalog, project)
    env = child_environment(
        dict(os.environ),
        spec.env or {},
        contract_environment(project.manifest, port, data_dir, token, os.getpid()),
    )
    plan = LaunchPlan(
        argv=spec.argv,
        cwd=spec.cwd if spec.cwd is not None else project.root,
        env=env,
        port=port,
        health_path=str(backend.health),
        start_timeout=backend.start_timeout,
        stop_timeout=backend.stop_timeout,
    )
    session = HostSession(plan, context.ports, context.events)
    session.start()
    url = f"http://127.0.0.1:{port}/?app_token={token}"
    lines.append(f"backend ready at {url}")
    _open(request, url)
    with contextlib.suppress(EOFError):
        input("dev: press enter to stop\n")
    session.stop()
    report = session.report()
    lines.append(f"backend stopped ({report.stop_kind}, exit {report.exit_code})")
    return url


def _run_static(project: Project, request: DevRequest, lines: list[str]) -> str:
    with StaticServer(project.frontend_dist()) as server:
        url = f"{server.url}/"
        lines.append(f"static frontend at {url}")
        _open(request, url)
        with contextlib.suppress(EOFError):
            input("dev: press enter to stop\n")
    return url


def _open(request: DevRequest, url: str) -> None:
    if not request.no_browser:
        webbrowser.open(url)


def _data_dir(project: Project) -> Path:
    data_dir = project.root / ".app-anything" / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


__all__ = ["DevRequest", "run"]
