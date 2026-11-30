from dataclasses import dataclass

from app_anything.checks.rule import RuleResult, Severity, Status
from app_anything.kernel.jsonvalue import JsonObject, JsonValue
from app_anything.project.project import Project

CHECK_SCHEMA = "app-anything/check@1"

_SEVERITY_ORDER = {Severity.INFO: 0, Severity.WARNING: 1, Severity.ERROR: 2}


@dataclass(frozen=True, slots=True)
class CheckOptionsSnapshot:
    target: str | None
    release: bool
    phase: str
    fail_on: Severity


@dataclass(frozen=True, slots=True)
class Report:
    project: Project
    results: tuple[RuleResult, ...]
    options: CheckOptionsSnapshot

    @classmethod
    def with_options(cls, project: Project, results: tuple[RuleResult, ...], options: object) -> "Report":
        target = getattr(options, "target", None)
        phase = getattr(options, "phase", None)
        fail_on = getattr(options, "fail_on", None)
        release = bool(getattr(options, "release", False))
        snapshot = CheckOptionsSnapshot(
            target=target.short if target is not None else None,
            release=release,
            phase=phase.value if phase is not None else "all",
            fail_on=fail_on if isinstance(fail_on, Severity) else Severity.ERROR,
        )
        return cls(project, results, snapshot)

    def failed(self) -> tuple[RuleResult, ...]:
        threshold = _SEVERITY_ORDER[self.options.fail_on]
        return tuple(
            result
            for result in self.results
            if result.status is Status.FAIL and _SEVERITY_ORDER[result.meta.severity] >= threshold
        )

    def failed_ids(self) -> set[str]:
        return {str(result.meta.id) for result in self.failed()}

    def internals(self) -> tuple[RuleResult, ...]:
        return tuple(result for result in self.results if result.status is Status.INTERNAL)

    def counts(self) -> dict[str, int]:
        counts = {"pass": 0, "fail": 0, "skipped": 0, "internal": 0}
        for result in self.results:
            key = result.status.value
            counts[key] = counts.get(key, 0) + 1
        return counts

    def exit_code(self) -> int:
        return 1 if self.failed() else 0

    def to_document(self) -> JsonObject:
        return {
            "schema": CHECK_SCHEMA,
            "project": str(self.project.root),
            "app": str(self.project.manifest.id),
            "options": {
                "target": self.options.target,
                "release": self.options.release,
                "phase": self.options.phase,
                "fail_on": self.options.fail_on.value,
            },
            "summary": self.counts(),
            "results": [_result_document(result) for result in self.results],
        }


def _result_document(result: RuleResult) -> JsonValue:
    document: dict[str, JsonValue] = {
        "id": str(result.meta.id),
        "title": result.meta.title,
        "severity": result.meta.severity.value,
        "phase": result.meta.phase.value,
        "status": result.status.value,
        "contract": result.meta.contract,
    }
    if result.detail:
        document["detail"] = result.detail
    if result.findings:
        document["findings"] = [
            {
                "message": finding.message,
                "severity": finding.severity.value,
                "location": finding.location.render() if finding.location else None,
                "fix": finding.fix,
            }
            for finding in result.findings
        ]
    return document


def summary_of(report: Report) -> tuple[int, int, int]:
    counts = report.counts()
    return counts["pass"], counts["fail"], counts["internal"]


__all__ = ["CHECK_SCHEMA", "Report", "summary_of"]
