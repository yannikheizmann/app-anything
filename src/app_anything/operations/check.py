from dataclasses import dataclass, field
from pathlib import Path

from app_anything.checks.engine import CheckOptions, run_checks
from app_anything.checks.reporters.base import reporter_for
from app_anything.checks.rule import PhaseSelection, Severity
from app_anything.kernel.errors import UsageError
from app_anything.kernel.jsonvalue import JsonValue
from app_anything.operations.base import OperationContext, OperationResult, operation
from app_anything.project.loader import load
from app_anything.project.project import Project
from app_anything.spec.reflect.fields import cli_positional, doc
from app_anything.spec.targets import Target, parse_target
from app_anything.spec.values import RuleId


@dataclass(frozen=True, slots=True)
class CheckRequest:
    project: Path = field(default=Path(), metadata=cli_positional(doc("Project root.")))
    target: tuple[str, ...] = field(default=(), metadata=doc("Also assess these targets."))
    phase: PhaseSelection = field(default=PhaseSelection.ALL, metadata=doc("static, dynamic or all."))
    release: bool = field(default=False, metadata=doc("Apply release-level severities."))
    rule: tuple[RuleId, ...] = field(default=(), metadata=doc("Run only these rules."))
    fail_on: Severity = field(default=Severity.ERROR, metadata=doc("Lowest severity that fails."))
    effective_config: bool = field(default=False, metadata=doc("Print the merged manifest with provenance."))


@operation("check", "Run the rule catalogue against a project")
def run(request: CheckRequest, context: OperationContext) -> OperationResult:
    project = load(request.project, context.catalog)
    if request.effective_config:
        return _effective_config(project)
    options = CheckOptions(
        target=_single_target(request.target),
        release=request.release,
        phase=request.phase,
        rules=request.rule,
        fail_on=request.fail_on,
    )
    report = run_checks(project, context.catalog, options, context.ports, context.events)
    return OperationResult(
        exit_code=report.exit_code(),
        document=report.to_document(),
        text=reporter_for(context.catalog, "text").render(report),
        payload=report,
    )


def _single_target(targets: tuple[str, ...]) -> Target | None:
    match targets:
        case ():
            return None
        case (single,):
            return parse_target(single)
        case _:
            raise UsageError("check assesses one target at a time")


def _effective_config(project: Project) -> OperationResult:
    effective = project.effective()
    lines = []
    for path in sorted(effective):
        source = project.provenance.get(path)
        origin = source.source if source is not None else "default"
        lines.append(f"{path} = {effective[path]!r} ({origin})")
    provenance: dict[str, JsonValue] = {
        path: {"source": item.source, "file": item.file, "pointer": item.pointer}
        for path, item in project.provenance.items()
    }
    return OperationResult(
        exit_code=0,
        document={"effective": effective, "provenance": provenance},
        text="\n".join(lines),
        payload=project,
    )


__all__ = ["CheckRequest", "run"]
