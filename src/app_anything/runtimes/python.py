import hashlib
import json
import os
import shutil
import subprocess
import sys
import venv as venv_module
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

_PYTHON_LOCKS = ("uv.lock", "poetry.lock", "Pipfile.lock", "requirements.txt")


@runtime("python")
class PythonRuntime:
    def accepts(self, requirement: RuntimeRequirement) -> bool:
        return requirement.name == "python"

    def host_launch(self, project: Project, backend: Backend) -> LaunchSpec:
        argv = _rewrite_entry(backend.entry.argv)
        lock = _find_lock(project, backend)
        # why: importing project files writes __pycache__ into the project
        # why: tree the contract declares immutable (rule AA301), and bytecode
        # why: caching is only an optimization, so switch it off
        # why: (https://docs.python.org/3/using/cmdline.html#envvar-PYTHONDONTWRITEBYTECODE)
        env = {"PYTHONDONTWRITEBYTECODE": "1"}
        if lock is None:
            return LaunchSpec(argv, cwd=project.root, env=env)
        if lock.name == "uv.lock":
            return LaunchSpec(("uv", "run", *argv), cwd=project.root, env=env)
        if lock.name == "requirements.txt":
            entry = list(argv)
            if entry and entry[0] in (sys.executable, "python", "python3"):
                entry[0] = _interpreter_for(lock)
            return LaunchSpec(tuple(entry), cwd=project.root, env=env)
        return LaunchSpec(argv, cwd=project.root, env=env)

    def collect(self, project: Project, backend: Backend, dest: Path) -> CollectedBackend:
        if backend.lock is None:
            raise RuntimeProviderError(
                "the python runtime provider requires backend.lock "
                "(none of uv.lock, poetry.lock, requirements.txt is declared)",
                hint="add a lock file and point backend.lock at it",
            )
        lock_path = project.root / str(backend.lock)
        if not lock_path.is_file():
            raise RuntimeProviderError(f"lock file {backend.lock} does not exist")
        files = expand_globs(project.root, backend.sources)
        copied = copy_files(project.root, (*files, lock_path), dest)
        return CollectedBackend(
            form="source",
            entry=tuple(backend.entry.argv),
            lock_file=str(backend.lock),
            files=copied,
        )

    def materialize(self, collected: CollectedBackend, target: Target, dest: Path) -> LaunchSpec:
        entry = list(collected.entry)
        if entry and entry[0] in ("python", "python3"):
            entry[0] = sys.executable
        return LaunchSpec(tuple(entry), cwd=dest)

    def requirements(self, target: Target) -> tuple[HostRequirement, ...]:
        return (HostRequirement("python", "Python 3.11 or newer", "python3"),)


def _rewrite_entry(argv: tuple[str, ...]) -> tuple[str, ...]:
    entry = list(argv)
    if entry and entry[0] in ("python", "python3"):
        entry[0] = sys.executable
    return tuple(entry)


def _find_lock(project: Project, backend: Backend) -> Path | None:
    if backend.lock is not None:
        candidate = project.root / str(backend.lock)
        return candidate if candidate.is_file() else None
    for name in _PYTHON_LOCKS:
        candidate = project.root / name
        if candidate.is_file():
            return candidate
    return None


def _interpreter_for(lock: Path) -> str:
    content = lock.read_text(encoding="utf-8")
    if not _has_requirements(content):
        return sys.executable
    venv_dir = _venv_dir(content)
    if not (venv_dir / ".aa-installed").is_file():
        _build_venv(venv_dir, lock)
    return str(_venv_python(venv_dir))


def _has_requirements(content: str) -> bool:
    return any(line.strip() and not line.strip().startswith("#") for line in content.splitlines())


def _venv_dir(lock_content: str) -> Path:
    digest = hashlib.sha256(lock_content.encode("utf-8")).hexdigest()[:16]
    return cache_dir() / "venvs" / digest


def _venv_python(venv_dir: Path) -> Path:
    if sys.platform == "win32":
        return venv_dir / "Scripts" / "python.exe"
    return venv_dir / "bin" / "python"


def _build_venv(venv_dir: Path, lock: Path) -> None:
    for stale in venv_dir.parent.glob(f"{venv_dir.name}.building-*"):
        shutil.rmtree(stale, ignore_errors=True)
    building = venv_dir.with_name(f"{venv_dir.name}.building-{os.getpid()}")
    shutil.rmtree(building, ignore_errors=True)
    shutil.rmtree(venv_dir, ignore_errors=True)
    # why: standalone-build interpreters abort when run as copied binaries but resolve through symlinks (https://github.com/astral-sh/python-build-standalone)
    venv_module.EnvBuilder(symlinks=os.name != "nt", with_pip=True).create(building)
    install = subprocess.run(
        [str(_venv_python(building)), "-m", "pip", "install", "--quiet", "--no-input", "-r", str(lock)],
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
    )
    if install.returncode != 0:
        detail = install.stderr.strip().splitlines()[-1] if install.stderr else ""
        raise RuntimeProviderError(f"pip install from {lock.name} failed", hint=detail)
    (building / ".aa-installed").write_text(json.dumps({"lock": str(lock)}), encoding="utf-8")
    building.rename(venv_dir)


__all__ = ["PythonRuntime"]
