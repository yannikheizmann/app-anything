import traceback
from dataclasses import dataclass
from typing import TypeVar, cast

from app_anything.checks.report import Report
from app_anything.checks.resolver import FactProvider, FactResolver, fact_index
from app_anything.checks.rule import (
    ApplicabilityInput,
    Finding,
    Location,
    Phase,
    PhaseSelection,
    RuleFn,
    RuleMeta,
    RuleResult,
    Severity,
    Status,
)
from app_anything.kernel.catalog import Catalog
from app_anything.kernel.events import EventSink
from app_anything.kernel.ports import Ports
from app_anything.project.project import Project
from app_anything.spec.manifest import Manifest
from app_anything.spec.targets import Target
from app_anything.spec.values import RuleId

T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class CheckOptions:
    target: Target | None = None
    release: bool = False
    phase: PhaseSelection = PhaseSelection.ALL
    rules: tuple[RuleId, ...] = ()
    fail_on: Severity = Severity.ERROR


class CheckContext:
    def __init__(self, resolver: FactResolver, meta: RuleMeta, severity: Severity) -> None:
        self._resolver = resolver
        self._meta = meta
        self._severity = severity

    def fact(self, fact_type: type[T]) -> T:
        return self._resolver.resolve(fact_type)

    @property
    def project(self) -> Project:
        return self._resolver.resolve(Project)

    @property
    def manifest(self) -> Manifest:
        return self._resolver.resolve(Manifest)

    def fail(self, at: Location | None, message: str) -> Finding:
        return Finding(
            rule=self._meta.id,
            severity=self._severity,
            status=Status.FAIL,
            message=message,
            location=at,
            fix=self._meta.fix,
            docs=f"spec/generated/rules.md#{self._meta.id}",
        )

    def note(self, at: Location | None, message: str) -> Finding:
        return Finding(
            rule=self._meta.id,
            severity=Severity.INFO,
            status=Status.NOTE,
            message=message,
            location=at,
            fix="",
            docs=f"spec/generated/rules.md#{self._meta.id}",
        )


def rule_entries(catalog: Catalog) -> dict[RuleId, tuple[RuleMeta, RuleFn]]:
    entries: dict[RuleId, tuple[RuleMeta, RuleFn]] = {}
    for contribution in catalog.rules:
        meta = cast(RuleMeta, contribution.meta)
        fn = cast(RuleFn, contribution.obj)
        entries[meta.id] = (meta, fn)
    return entries


def run_checks(
    project: Project,
    catalog: Catalog,
    options: CheckOptions,
    ports: Ports,
    events: EventSink,
) -> Report:
    resolver = FactResolver(
        fact_index(catalog),
        {
            Project: project,
            Manifest: project.manifest,
            Catalog: catalog,
            Ports: ports,
            CheckOptions: options,
            EventSink: events,
        },
    )
    entries = rule_entries(catalog)
    results = tuple(_run_rule(meta, fn, resolver, options) for _rule_id, (meta, fn) in sorted(entries.items()))
    return Report.with_options(project, results, options)


def _run_rule(meta: RuleMeta, fn: RuleFn, resolver: FactResolver, options: CheckOptions) -> RuleResult:
    if not _selected(meta, options):
        return RuleResult(meta, Status.SKIPPED, detail="not selected")
    info = applicability_input(resolver.resolve(Manifest), options)
    if not meta.applies.check(info):
        return RuleResult(meta, Status.SKIPPED, detail=meta.applies.reason)
    severity = _severity(meta, options)
    context = CheckContext(resolver, meta, severity)
    findings: list[Finding] = []
    try:
        findings.extend(fn(context))
    except Exception:
        return RuleResult(meta, Status.INTERNAL, detail=traceback.format_exc(limit=8))
    if any(finding.status is Status.FAIL for finding in findings):
        return RuleResult(meta, Status.FAIL, findings=tuple(findings))
    return RuleResult(meta, Status.PASS, findings=tuple(findings))


def _severity(meta: RuleMeta, options: CheckOptions) -> Severity:
    if options.release and meta.id == RuleId("AA401"):
        return Severity.ERROR
    return meta.severity


def _selected(meta: RuleMeta, options: CheckOptions) -> bool:
    if options.rules and meta.id not in options.rules:
        return False
    if options.phase is PhaseSelection.STATIC_ONLY:
        return meta.phase is not Phase.DYNAMIC
    if options.phase is PhaseSelection.DYNAMIC_ONLY:
        return meta.phase is not Phase.STATIC
    return True


def applicability_input(manifest: Manifest, options: CheckOptions) -> ApplicabilityInput:
    return ApplicabilityInput(
        has_backend=manifest.backend is not None,
        requires=manifest.requires,
        target=options.target.short if options.target is not None else None,
        release=options.release,
    )


__all__ = [
    "CheckContext",
    "CheckOptions",
    "FactProvider",
    "applicability_input",
    "rule_entries",
    "run_checks",
]
