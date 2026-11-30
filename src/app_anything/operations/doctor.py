from dataclasses import dataclass, field

from app_anything.creators.selection import entries
from app_anything.kernel.jsonvalue import JsonValue
from app_anything.operations.base import OperationContext, OperationResult, operation
from app_anything.spec.reflect.fields import doc
from app_anything.spec.targets import parse_target


@dataclass(frozen=True, slots=True)
class DoctorRequest:
    target: tuple[str, ...] = field(default=(), metadata=doc("Check readiness for these targets only."))


@operation("doctor", "Report host readiness for every creator target")
def run(request: DoctorRequest, context: OperationContext) -> OperationResult:
    findings: list[dict[str, JsonValue]] = []
    missing = 0
    for identifier, creator in entries(context.catalog):
        for target_name in _targets(creator.describe().targets, request.target):
            for requirement in creator.requirements(parse_target(target_name)):
                present = requirement.satisfied(context.ports.environment)
                if not present:
                    missing += 1
                findings.append(
                    {
                        "creator": identifier,
                        "target": target_name,
                        "requirement": requirement.id,
                        "title": requirement.title,
                        "tool": requirement.tool,
                        "when": requirement.when,
                        "ok": present,
                    }
                )
    lines = [
        f"[{'ok' if finding['ok'] else 'MISSING'}] {finding['creator']} {finding['target']}: {finding['title']}"
        for finding in findings
    ]
    return OperationResult(
        exit_code=1 if missing else 0,
        document={"missing": missing, "requirements": findings},
        text="\n".join(lines),
    )


def _targets(declared: tuple[str, ...], wanted: tuple[str, ...]) -> tuple[str, ...]:
    targets = tuple(sorted(declared))
    if not wanted:
        return targets
    return tuple(target for target in targets if target in wanted)


__all__ = ["DoctorRequest", "run"]
