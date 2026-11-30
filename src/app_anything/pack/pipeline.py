import json
import os
import shutil
import subprocess
import zipfile
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Protocol, cast

from app_anything import __version__
from app_anything.checks.engine import CheckOptions, run_checks
from app_anything.checks.report import Report
from app_anything.checks.rule import PhaseSelection
from app_anything.kernel.catalog import Catalog
from app_anything.kernel.errors import PackageError
from app_anything.kernel.events import ArtifactWritten, EventSink, StepFinished, StepStarted
from app_anything.kernel.ports import Ports
from app_anything.pack.digest import digest_directory
from app_anything.project.project import Project
from app_anything.runtimes.provider import RuntimeProvider
from app_anything.spec.constants import PACKAGE_MANIFEST_NAME
from app_anything.spec.package import BackendForm, CheckSummary, PackageManifest
from app_anything.spec.reflect.encode import canonical_json


@dataclass(frozen=True, slots=True)
class PackOptions:
    out: Path | None = None
    zip: bool = False
    allow_errors: bool = False
    dynamic: bool = False


@dataclass(frozen=True, slots=True)
class PackState:
    project: Project
    catalog: Catalog
    options: PackOptions
    ports: Ports
    events: EventSink
    out_dir: Path
    report: Report | None = None
    backend_form: BackendForm = BackendForm.NONE


class PackStep(Protocol):
    name: str

    def run(self, state: PackState) -> PackState: ...


class Prepare:
    name = "prepare"

    def run(self, state: PackState) -> PackState:
        if state.out_dir.exists():
            shutil.rmtree(state.out_dir)
        state.out_dir.mkdir(parents=True)
        return state


class GateOnChecks:
    name = "checks"

    def run(self, state: PackState) -> PackState:
        options = CheckOptions(phase=PhaseSelection.ALL if state.options.dynamic else PhaseSelection.STATIC_ONLY)
        report = run_checks(state.project, state.catalog, options, state.ports, state.events)
        if report.failed() and not state.options.allow_errors:
            failed = ", ".join(sorted(report.failed_ids()))
            raise PackageError(
                f"checks failed and gate is closed: {failed}",
                hint="fix the findings, or pack with --allow-errors",
            )
        return replace(state, report=report)


class BuildFrontend:
    name = "build-frontend"

    def run(self, state: PackState) -> PackState:
        build = state.project.manifest.frontend.build
        if build is None:
            return state
        completed = subprocess.run(
            list(build.argv),
            cwd=state.project.root,
            capture_output=True,
            text=True,
            check=False,
        )
        if completed.returncode != 0:
            raise PackageError(
                f"frontend build failed with exit code {completed.returncode}: {completed.stderr[-500:]}",
            )
        return state


class CopyFrontend:
    name = "copy-frontend"

    def run(self, state: PackState) -> PackState:
        dist = state.project.frontend_dist()
        if not dist.is_dir():
            raise PackageError(f"frontend dist folder {dist} does not exist")
        excluded = _excluded_from_frontend(dist, state.out_dir)
        shutil.copytree(
            dist,
            state.out_dir / "frontend",
            ignore=lambda directory, names: _ignored_names(directory, names, excluded),
        )
        return state


def _excluded_from_frontend(dist: Path, out_dir: Path) -> set[Path]:
    excluded = {out_dir.resolve()}
    output_root = out_dir.resolve().parent
    if output_root != dist.resolve():
        excluded.add(output_root)
    return excluded


def _ignored_names(directory: str | os.PathLike[str], names: list[str], excluded: set[Path]) -> set[str]:
    ignored = {".git", "__pycache__", ".venv"}
    for name in names:
        if (Path(directory) / name).resolve() in excluded:
            ignored.add(name)
    return ignored


class CollectBackend:
    name = "collect-backend"

    def run(self, state: PackState) -> PackState:
        backend = state.project.manifest.backend
        if backend is None:
            return state
        provider = _provider_for(state.catalog, backend.runtime.name)
        collected = provider.collect(state.project, backend, state.out_dir / "backend" / "source")
        form = BackendForm.PREBUILT if collected.form == "prebuilt" else BackendForm.SOURCE
        return replace(state, backend_form=form)


class CopyAssets:
    name = "copy-assets"

    def run(self, state: PackState) -> PackState:
        icon = state.project.icon_path()
        if icon.is_file():
            assets = state.out_dir / "assets"
            assets.mkdir(exist_ok=True)
            shutil.copy2(icon, assets / "icon.png")
        return state


class WriteReports:
    name = "write-reports"

    def run(self, state: PackState) -> PackState:
        report = state.report
        reports_dir = state.out_dir / "reports"
        reports_dir.mkdir(parents=True, exist_ok=True)
        if report is not None:
            document = dict(report.to_document())
        else:
            document = {"schema": "app-anything/check@1", "results": []}
        document.pop("project", None)
        (reports_dir / "check.json").write_text(json.dumps(document, sort_keys=True, indent=2), encoding="utf-8")
        return state


class WritePackageManifest:
    name = "package-manifest"

    def run(self, state: PackState) -> PackState:
        report = state.report
        if report is None:
            summary = CheckSummary(passed=0, failed=0, errors=0)
        else:
            counts = report.counts()
            summary = CheckSummary(passed=counts["pass"], failed=counts["fail"], errors=counts["internal"])
        files, digest = digest_directory(state.out_dir, skip=(PACKAGE_MANIFEST_NAME,))
        package = PackageManifest(
            manifest=state.project.manifest,
            backend_form=state.backend_form,
            files=files,
            digest=digest,
            created_with=__version__,
            checks=summary,
        )
        path = state.out_dir / PACKAGE_MANIFEST_NAME
        path.write_text(canonical_json(package), encoding="utf-8")
        return state


class Archive:
    name = "archive"

    def run(self, state: PackState) -> PackState:
        if not state.options.zip:
            return state
        archive_path = state.out_dir.with_suffix(".aapkg.zip")
        if archive_path.exists():
            archive_path.unlink()
        _zip_directory(state.out_dir, archive_path)
        state.events.emit(ArtifactWritten(str(archive_path), "package-zip"))
        return state


PIPELINE: tuple[PackStep, ...] = (
    Prepare(),
    GateOnChecks(),
    BuildFrontend(),
    CopyFrontend(),
    CollectBackend(),
    CopyAssets(),
    WriteReports(),
    WritePackageManifest(),
    Archive(),
)


def default_out_dir(project: Project, options: PackOptions) -> Path:
    if options.out is not None:
        return options.out
    return project.root / "dist" / f"{project.manifest.id}-{project.manifest.version}.aapkg"


def run_pack(
    project: Project,
    catalog: Catalog,
    options: PackOptions,
    ports: Ports,
    events: EventSink,
) -> Path:
    out_dir = default_out_dir(project, options)
    state = PackState(project, catalog, options, ports, events, out_dir)
    for step in PIPELINE:
        events.emit(StepStarted(step.name))
        state = step.run(state)
        events.emit(StepFinished(step.name, 0.0))
    events.emit(ArtifactWritten(str(out_dir), "package"))
    return out_dir


def _provider_for(catalog: Catalog, name: str) -> RuntimeProvider:
    for contribution in catalog.runtimes:
        provider = cast(RuntimeProvider, contribution.obj)
        if contribution.key == name:
            return provider
    raise PackageError(
        f"no runtime provider for {name!r}",
        hint="install a provider plugin or use one of: python, node, binary",
    )


def _zip_directory(source: Path, archive_path: Path) -> None:
    with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(source.rglob("*")):
            if not path.is_file():
                continue
            relative = path.relative_to(source).as_posix()
            info = zipfile.ZipInfo(relative, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, path.read_bytes())


__all__ = [
    "PIPELINE",
    "PackOptions",
    "PackState",
    "PackStep",
    "default_out_dir",
    "run_pack",
]
