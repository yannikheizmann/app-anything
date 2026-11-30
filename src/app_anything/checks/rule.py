from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from enum import Enum

from app_anything.kernel.marks import ContributionKind, marked
from app_anything.spec.values import CapabilityId, RelPath, RuleId


class Severity(Enum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class Phase(Enum):
    STATIC = "static"
    DYNAMIC = "dynamic"


class PhaseSelection(Enum):
    ALL = "all"
    STATIC_ONLY = "static"
    DYNAMIC_ONLY = "dynamic"

    def includes(self, phase: Phase) -> bool:
        return self is PhaseSelection.ALL or self.value == phase.value


class Status(Enum):
    PASS = "pass"
    FAIL = "fail"
    SKIPPED = "skipped"
    INTERNAL = "internal"
    NOTE = "note"


@dataclass(frozen=True, slots=True)
class Location:
    file: str
    line: int | None = None

    def render(self) -> str:
        return f"{self.file}:{self.line}" if self.line is not None else self.file


@dataclass(frozen=True, slots=True)
class ApplicabilityInput:
    has_backend: bool
    requires: tuple[CapabilityId, ...]
    target: str | None
    release: bool


@dataclass(frozen=True, slots=True)
class Applicability:
    predicate: Callable[[ApplicabilityInput], bool]
    reason: str

    def check(self, info: ApplicabilityInput) -> bool:
        return self.predicate(info)

    def __and__(self, other: "Applicability") -> "Applicability":
        return Applicability(
            lambda info: self.predicate(info) and other.predicate(info),
            f"{self.reason} and {other.reason}",
        )

    def __or__(self, other: "Applicability") -> "Applicability":
        return Applicability(
            lambda info: self.predicate(info) or other.predicate(info),
            f"{self.reason} or {other.reason}",
        )


def always() -> Applicability:
    return Applicability(lambda _info: True, "always")


def requires(capability: str) -> Applicability:
    wanted = CapabilityId(capability)

    def predicate(info: ApplicabilityInput) -> bool:
        return wanted in info.requires

    return Applicability(predicate, f"requires {capability}")


def has_backend() -> Applicability:
    return Applicability(lambda info: info.has_backend, "has a backend")


def target_in(*platforms: str) -> Applicability:
    def predicate(info: ApplicabilityInput) -> bool:
        return info.target is None or info.target in platforms

    return Applicability(predicate, f"target in {', '.join(platforms)}")


def release_only() -> Applicability:
    return Applicability(lambda info: info.release or info.target is None, "release checks")


def target_requested() -> Applicability:
    return Applicability(lambda info: info.target is not None, "only when a target is requested")


@dataclass(frozen=True, slots=True)
class RuleMeta:
    id: RuleId
    title: str
    severity: Severity
    phase: Phase
    applies: Applicability = field(default_factory=always)
    rationale: str = ""
    fix: str = ""
    contract: str | None = None


@dataclass(frozen=True, slots=True)
class Finding:
    rule: RuleId
    severity: Severity
    status: Status
    message: str
    location: Location | None = None
    fix: str = ""
    docs: str = ""


@dataclass(frozen=True, slots=True)
class RuleResult:
    meta: RuleMeta
    status: Status
    findings: tuple[Finding, ...] = ()
    detail: str = ""

    @property
    def id(self) -> RuleId:
        return self.meta.id


RuleFn = Callable[..., Iterator[Finding]]


def rule(meta: RuleMeta) -> Callable[[RuleFn], RuleFn]:
    return marked(ContributionKind.RULE, meta)


def location(file: str | RelPath, line: int | None = None) -> Location:
    return Location(str(file), line)


__all__ = [
    "Applicability",
    "ApplicabilityInput",
    "Finding",
    "Location",
    "Phase",
    "PhaseSelection",
    "RuleFn",
    "RuleMeta",
    "RuleResult",
    "Severity",
    "Status",
    "always",
    "has_backend",
    "location",
    "release_only",
    "requires",
    "rule",
    "target_in",
    "target_requested",
]
