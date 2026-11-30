import tomllib
from pathlib import Path

from app_anything.kernel.jsonvalue import JsonValue
from app_anything.project.sources.base import PartialManifest, source


@source("pyproject", 40)
class PyprojectSource:
    def read(self, root: Path) -> PartialManifest | None:
        path = root / "pyproject.toml"
        if not path.is_file():
            return None
        with path.open("rb") as handle:
            document = tomllib.load(handle)
        project = document.get("project")
        if not isinstance(project, dict):
            return None
        partial: PartialManifest = {}
        _entry(partial, "name", project.get("name"))
        _entry(partial, "version", project.get("version"))
        requires_python = project.get("requires-python")
        if isinstance(requires_python, str) and requires_python:
            partial["backend.runtime"] = (
                f"python{requires_python}",
                "pyproject.toml",
                "$.backend.runtime",
            )
        return partial


def _entry(partial: PartialManifest, path: str, value: JsonValue) -> None:
    if value is not None:
        partial[path] = (value, "pyproject.toml", f"$.{path.replace('.', '.')}")


__all__ = ["PyprojectSource"]
