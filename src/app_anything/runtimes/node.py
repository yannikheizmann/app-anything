import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from app_anything.kernel.errors import RuntimeProviderError
from app_anything.kernel.requirements import HostRequirement
from app_anything.project.project import Project
from app_anything.runtimes.cache import cache_dir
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
_NPM_LOCKS = ("package-lock.json", "npm-shrinkwrap.json")


@runtime("node")
class NodeRuntime:
    def accepts(self, requirement: RuntimeRequirement) -> bool:
        return requirement.name == "node"

    def host_launch(self, project: Project, backend: Backend) -> LaunchSpec:
        argv = tuple(backend.entry.argv)
        lock = _find_lock(project, backend)
        if lock is None or lock.name not in _NPM_LOCKS:
            return LaunchSpec(argv, cwd=project.root)
        env_dir = _node_env_dir(lock)
        _ensure_env(env_dir, lock)
        # why: the dynamic probe runs the backend from a snapshot without
        # why: node_modules, so resolution has to go through NODE_PATH; the
        # why: dependency tree is installed once per lock content, like the
        # why: python provider's cached venv. NODE_PATH only affects CommonJS
        # why: require, which is what a backend entry is checked against
        return LaunchSpec(argv, cwd=project.root, env={"NODE_PATH": str(env_dir / "node_modules")})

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


def _node_env_dir(lock: Path) -> Path:
    content = lock.read_text(encoding="utf-8")
    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()[:16]
    return cache_dir() / "node-envs" / digest


def _ensure_env(env_dir: Path, lock: Path) -> None:
    if (env_dir / ".aa-installed").is_file():
        return
    for stale in env_dir.parent.glob(f"{env_dir.name}.building-*"):
        shutil.rmtree(stale, ignore_errors=True)
    building = env_dir.with_name(f"{env_dir.name}.building-{os.getpid()}")
    shutil.rmtree(building, ignore_errors=True)
    shutil.rmtree(env_dir, ignore_errors=True)
    building.mkdir(parents=True)
    package = lock.parent / "package.json"
    if not package.is_file():
        shutil.rmtree(building, ignore_errors=True)
        raise RuntimeProviderError(
            "npm ci needs package.json next to the lock file",
            hint=f"commit {package.name} next to {lock.name}",
        )
    shutil.copy2(package, building / "package.json")
    shutil.copy2(lock, building / lock.name)
    install = subprocess.run(
        [*_npm_argv(), "ci", "--silent", "--no-audit", "--no-fund", "--prefix", str(building)],
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
    )
    if install.returncode != 0:
        detail = install.stderr.strip().splitlines()[-1] if install.stderr else ""
        shutil.rmtree(building, ignore_errors=True)
        raise RuntimeProviderError(f"npm ci from {lock.name} failed", hint=detail)
    (building / ".aa-installed").write_text(json.dumps({"lock": str(lock)}), encoding="utf-8")
    building.rename(env_dir)


def _npm_argv() -> list[str]:
    node = shutil.which("node")
    if node is None:
        raise RuntimeProviderError("node is not installed", hint="install Node.js 20 or newer")
    # why: npm is a batch file on windows, which CreateProcess refuses to run
    # why: directly, so invoke the javascript entry through node itself
    cli = Path(node).parent / "node_modules" / "npm" / "bin" / "npm-cli.js"
    if cli.is_file():
        return [node, str(cli)]
    if sys.platform != "win32":
        npm = shutil.which("npm")
        if npm is not None:
            return [npm]
    raise RuntimeProviderError("npm is not available", hint="install Node.js 20 or newer")


__all__ = ["NodeRuntime"]
