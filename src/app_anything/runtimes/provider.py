import shutil
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from app_anything.kernel.jsonvalue import JsonValue
from app_anything.kernel.marks import ContributionKind, marked
from app_anything.kernel.requirements import HostRequirement  # why: re-exported for providers
from app_anything.project.project import Project
from app_anything.spec.manifest import Backend
from app_anything.spec.targets import Target
from app_anything.spec.values import Glob, RuntimeRequirement


@dataclass(frozen=True, slots=True)
class LaunchSpec:
    argv: tuple[str, ...]
    cwd: Path | None = None
    env: dict[str, str] | None = None


@dataclass(frozen=True, slots=True)
class CollectedBackend:
    form: str
    entry: tuple[str, ...]
    lock_file: str | None = None
    files: tuple[str, ...] = ()


class RuntimeProvider(Protocol):
    def accepts(self, requirement: RuntimeRequirement) -> bool: ...

    def host_launch(self, project: Project, backend: Backend) -> LaunchSpec: ...

    def collect(self, project: Project, backend: Backend, dest: Path) -> CollectedBackend: ...

    def materialize(self, collected: CollectedBackend, target: Target, dest: Path) -> LaunchSpec: ...

    def requirements(self, target: Target) -> tuple[HostRequirement, ...]: ...


@dataclass(frozen=True, slots=True)
class RuntimeMeta:
    id: str


def runtime(identifier: str) -> Callable[[type], object]:
    def apply(cls: type) -> object:
        instance = cls()
        return marked(ContributionKind.RUNTIME, RuntimeMeta(identifier))(instance)

    return apply


def expand_globs(root: Path, patterns: tuple[Glob, ...]) -> tuple[Path, ...]:
    matched: dict[Path, None] = {}
    for pattern in patterns:
        for path in root.glob(str(pattern)):
            if path.is_file():
                matched[path] = None
    return tuple(sorted(matched))


def copy_files(root: Path, files: tuple[Path, ...], dest: Path) -> tuple[str, ...]:
    copied: list[str] = []
    for path in files:
        relative = path.relative_to(root)
        target = dest / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
        # why: the package format is platform-independent, so recorded paths
        # why: are always posix
        copied.append(relative.as_posix())
    return tuple(copied)  # type: ignore[return-value]


def requirement_data(requirement: RuntimeRequirement) -> JsonValue:
    return requirement.render()


__all__ = [
    "CollectedBackend",
    "LaunchSpec",
    "RuntimeMeta",
    "RuntimeProvider",
    "copy_files",
    "expand_globs",
    "runtime",
]
