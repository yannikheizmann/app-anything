from dataclasses import dataclass, field
from pathlib import Path

from app_anything.host.probe import probe_backend
from app_anything.operations.base import OperationContext, OperationResult, operation
from app_anything.project.loader import load
from app_anything.spec.reflect.fields import cli_positional, doc


@dataclass(frozen=True, slots=True)
class ProbeRequest:
    project: Path = field(default=Path(), metadata=cli_positional(doc("Project root.")))


@operation("probe", "Run one sandboxed host session and report contract violations")
def run(request: ProbeRequest, context: OperationContext) -> OperationResult:
    project = load(request.project, context.catalog)
    result = probe_backend(project, context.catalog, context.ports, context.events)
    return OperationResult(
        exit_code=0,
        document=result.to_document(),
        text=result.render(),
    )


__all__ = ["ProbeRequest", "run"]
