import tomllib
from pathlib import Path

from app_anything.project.detect.proposal import Evidence, Facet, Proposal, detector
from app_anything.project.sources.base import read_json_file


def _slug(name: str) -> str:
    return "".join(char if char.isalnum() else "-" for char in name.lower()).strip("-")


def _from_npm(name: str) -> str:
    if name.startswith("@") and "/" in name:
        scope, package = name.split("/", 1)
        return f"io.github.{_slug(scope[1:])}.{_slug(package)}"
    return f"app.{_slug(name)}"


@detector("package-metadata", Facet.IDENTITY)
class PackageMetadataDetector:
    def detect(self, root: Path) -> Proposal | None:
        package = read_json_file(root / "package.json")
        if isinstance(package, dict):
            name = package.get("name")
            version = package.get("version")
            if isinstance(name, str) and isinstance(version, str):
                return Proposal(
                    detector="package-metadata",
                    facet=Facet.IDENTITY,
                    values={"id": _from_npm(name), "name": name, "version": version},
                    confidence=0.5,
                    evidence=(Evidence("package.json", f"name {name}, version {version}"),),
                )
        pyproject_path = root / "pyproject.toml"
        pyproject: dict[str, object] = {}
        if pyproject_path.is_file():
            with pyproject_path.open("rb") as handle:
                pyproject = tomllib.load(handle)
        project = pyproject.get("project")
        if isinstance(project, dict):
            name = project.get("name")
            version = project.get("version")
            if isinstance(name, str) and isinstance(version, str):
                return Proposal(
                    detector="package-metadata",
                    facet=Facet.IDENTITY,
                    values={"id": f"app.{_slug(name)}", "name": name, "version": version},
                    confidence=0.5,
                    evidence=(Evidence("pyproject.toml", f"name {name}, version {version}"),),
                )
        return None


__all__ = ["PackageMetadataDetector"]
