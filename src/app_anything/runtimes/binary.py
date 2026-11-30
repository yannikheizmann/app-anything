from pathlib import Path

from app_anything.kernel.errors import RuntimeProviderError
from app_anything.kernel.requirements import HostRequirement
from app_anything.project.project import Project
from app_anything.runtimes.provider import (
    CollectedBackend,
    LaunchSpec,
    copy_files,
    expand_globs,
    runtime,
)
from app_anything.spec.manifest import Backend
from app_anything.spec.targets import Target
from app_anything.spec.values import RuntimeRequirement


@runtime("binary")
class BinaryRuntime:
    def accepts(self, requirement: RuntimeRequirement) -> bool:
        return requirement.name == "binary"

    def host_launch(self, project: Project, backend: Backend) -> LaunchSpec:
        _require_prebuilt(backend)
        return LaunchSpec(tuple(backend.entry.argv), cwd=project.root)

    def collect(self, project: Project, backend: Backend, dest: Path) -> CollectedBackend:
        _require_prebuilt(backend)
        binaries = []
        for triple, relative in backend.prebuilt.items():
            source = project.root / str(relative)
            if not source.is_file():
                raise RuntimeProviderError(f"prebuilt binary {relative} for {triple} does not exist")
            binaries.append(source)
        files = dict.fromkeys(expand_globs(project.root, backend.sources))
        files.update(dict.fromkeys(binaries))
        copied = copy_files(project.root, tuple(files), dest)
        return CollectedBackend(form="prebuilt", entry=tuple(backend.entry.argv), files=copied)

    def materialize(self, collected: CollectedBackend, target: Target, dest: Path) -> LaunchSpec:
        return LaunchSpec(collected.entry, cwd=dest)

    def requirements(self, target: Target) -> tuple[HostRequirement, ...]:
        return ()


def _require_prebuilt(backend: Backend) -> None:
    if not backend.prebuilt:
        raise RuntimeProviderError(
            "the binary runtime provider requires backend.prebuilt entries",
            hint="map each target triple to a binary, or use a source-based runtime",
        )


__all__ = ["BinaryRuntime"]
