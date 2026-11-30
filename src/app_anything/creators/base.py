import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol, runtime_checkable

from app_anything.kernel.jsonvalue import JsonValue
from app_anything.kernel.marks import ContributionKind, marked
from app_anything.kernel.requirements import HostRequirement
from app_anything.spec.compat import CapabilitySupport, Support
from app_anything.spec.targets import Target
from app_anything.spec.values import CapabilityId


@dataclass(frozen=True, slots=True)
class CreatorInfo:
    id: str
    version: str
    targets: tuple[str, ...]
    capability_set: int
    offers: dict[CapabilityId, CapabilitySupport]
    protocol: int = 1


@dataclass(frozen=True, slots=True)
class Artifact:
    path: Path
    kind: str
    target: str


@dataclass(frozen=True, slots=True)
class CreateResult:
    artifacts: tuple[Artifact, ...]
    notes: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class SigningCredentials:
    values: dict[str, str]


@dataclass(frozen=True, slots=True)
class Toolchain:
    run: Callable[[tuple[str, ...], Path | None, str | None], tuple[int, str]]
    cache_dir: Path

    def execute(self, argv: tuple[str, ...], cwd: Path | None = None, stdin: str | None = None) -> tuple[int, str]:
        return self.run(argv, cwd, stdin)


def real_toolchain(cache_dir: Path) -> Toolchain:
    def run(argv: tuple[str, ...], cwd: Path | None, stdin: str | None) -> tuple[int, str]:
        try:
            completed = subprocess.run(argv, cwd=cwd, input=stdin, capture_output=True, text=True, check=False)
        except FileNotFoundError:
            return 127, f"{argv[0]}: command not found\n"
        output = completed.stdout if completed.stderr == "" else completed.stdout + completed.stderr
        return completed.returncode, output

    return Toolchain(run, cache_dir)


@dataclass(frozen=True, slots=True)
class CreateRequest:
    package_path: Path
    target: Target
    out_dir: Path
    options: dict[str, object] = field(default_factory=dict)
    signing: SigningCredentials | None = None


class Creator(Protocol):
    def describe(self) -> CreatorInfo: ...

    def requirements(self, target: Target) -> tuple[HostRequirement, ...]: ...

    def create(self, request: CreateRequest, tools: Toolchain, events: object) -> CreateResult: ...


@dataclass(frozen=True, slots=True)
class SmokeResult:
    ok: bool
    detail: str


@runtime_checkable
class Smokeable(Protocol):
    def smoke(self, artifact: Path) -> SmokeResult: ...


def creator(info: CreatorInfo) -> Callable[[type], object]:
    def apply(cls: type) -> object:
        instance = cls()
        return marked(ContributionKind.CREATOR, info)(instance)

    return apply


def offers_of(mapping: dict[str, tuple["Support", str]]) -> dict[CapabilityId, CapabilitySupport]:
    result: dict[CapabilityId, CapabilitySupport] = {}
    for capability, level_and_note in mapping.items():
        level, note = level_and_note
        result[CapabilityId(capability)] = CapabilitySupport(CapabilityId(capability), level, note)
    return result


def json_options(options: dict[str, JsonValue]) -> dict[str, object]:
    return dict(options)


__all__ = [
    "Artifact",
    "CreateRequest",
    "CreateResult",
    "Creator",
    "CreatorInfo",
    "SigningCredentials",
    "SmokeResult",
    "Smokeable",
    "Toolchain",
    "creator",
    "json_options",
    "offers_of",
]
