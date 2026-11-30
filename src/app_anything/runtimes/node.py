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

_NODE_LOCKS = ("package-lock.json", "npm-shrinkwrap.json", "pnpm-lock.yaml", "yarn.lock")


@runtime("node")
class NodeRuntime:
    def accepts(self, requirement: RuntimeRequirement) -> bool:
        return requirement.name == "node"

    def host_launch(self, project: Project, backend: Backend) -> LaunchSpec:
        return LaunchSpec(tuple(backend.entry.argv), cwd=project.root)

    def collect(self, project: Project, backend: Backend, dest: Path) -> CollectedBackend:
        lock_path = _find_lock(project, backend)
        if lock_path is None:
            raise RuntimeProviderError(
                "the node runtime provider requires a lock file (package-lock.json or similar)",
                hint="commit a lock file and point backend.lock at it",
            )
        files = expand_globs(project.root, backend.sources)
        copied = copy_files(project.root, (*files, lock_path), dest)
        return CollectedBackend(
            form="source",
            entry=tuple(backend.entry.argv),
            lock_file=lock_path.name,
            files=copied,
        )

    def materialize(self, collected: CollectedBackend, target: Target, dest: Path) -> LaunchSpec:
        return LaunchSpec(collected.entry, cwd=dest)

    def requirements(self, target: Target) -> tuple[HostRequirement, ...]:
        return (HostRequirement("node", "Node.js 20 or newer", "node"),)


def _find_lock(project: Project, backend: Backend) -> Path | None:
    if backend.lock is not None:
        candidate = project.root / str(backend.lock)
        return candidate if candidate.is_file() else None
    for name in _NODE_LOCKS:
        candidate = project.root / name
        if candidate.is_file():
            return candidate
    return None


__all__ = ["NodeRuntime"]
