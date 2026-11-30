from app_anything.checks.engine import CheckOptions
from app_anything.checks.facts.base import fact
from app_anything.host.probe import ProbeResult, probe_backend
from app_anything.kernel.catalog import Catalog
from app_anything.kernel.events import EventSink
from app_anything.kernel.ports import Ports
from app_anything.project.project import Project


def backend_probe(
    project: Project,
    catalog: Catalog,
    ports: Ports,
    events: EventSink,
    options: CheckOptions,
) -> ProbeResult:
    if project.manifest.backend is None:
        return ProbeResult(
            attempted=False,
            started=False,
            ready=False,
            port=0,
            health_status=None,
            bound_external=None,
            browser_opened=False,
            token_status="absent",
            wildcard_cors=False,
            project_writes=(),
            home_writes=0,
            stdout_lines=0,
            stderr_tail=(),
            stop_kind="none",
            survivors=(),
            start_seconds=0.0,
        )
    return probe_backend(project, catalog, ports, events)


backend_probe_fact = fact(backend_probe)


__all__ = ["backend_probe", "backend_probe_fact"]
