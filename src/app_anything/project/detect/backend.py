import tomllib
from collections.abc import Mapping
from pathlib import Path

from app_anything.kernel.jsonvalue import JsonValue
from app_anything.project.detect.proposal import Evidence, Facet, Proposal, detector
from app_anything.project.sources.base import read_json_file


def _package(root: Path) -> dict[str, JsonValue]:
    document = read_json_file(root / "package.json")
    return document if isinstance(document, dict) else {}


def _depends(package: Mapping[str, JsonValue], name: str) -> bool:
    for key in ("dependencies", "devDependencies"):
        section = package.get(key)
        if isinstance(section, dict) and name in section:
            return True
    return False


def _pyproject(root: Path) -> dict[str, object]:
    path = root / "pyproject.toml"
    if not path.is_file():
        return {}
    with path.open("rb") as handle:
        return tomllib.load(handle)


def _pyproject_depends(root: Path, name: str) -> bool:
    document = _pyproject(root)
    project = document.get("project")
    if not isinstance(project, dict):
        return False
    dependencies = project.get("dependencies", ())
    return any(isinstance(item, str) and item.split(">=")[0].split("==")[0].strip() == name for item in dependencies)


def _requirements_mention(root: Path, name: str) -> bool:
    path = root / "requirements.txt"
    if not path.is_file():
        return False
    return any(name in line for line in path.read_text(encoding="utf-8", errors="replace").splitlines())


def _any_dependency(root: Path, package: Mapping[str, JsonValue], name: str) -> bool:
    return _depends(package, name) or _pyproject_depends(root, name) or _requirements_mention(root, name)


def _flask_entry(root: Path) -> str:
    # why: `flask run` never reads PORT (flask 3 hard-codes 5000), so a
    # why: proposal can only honor the contract through the app's own main
    # why: block (https://flask.palletsprojects.com/en/stable/cli/)
    app_py = root / "app.py"
    if app_py.is_file():
        text = app_py.read_text(encoding="utf-8", errors="replace")
        # why: both conformant shapes go through the main block: app.run(...)
        # why: and a werkzeug server started with serve_forever()
        if "__main__" in text and (".run(" in text or "serve_forever(" in text):
            return "python app.py"
    return "python -m flask --app app run --host=127.0.0.1"


def _fastapi_entry(root: Path) -> str:
    # why: uvicorn reads UVICORN_PORT, not the contract's PORT, so prefer
    # why: the app's own main block when one exists (https://www.uvicorn.org/#command-line)
    app_py = root / "app.py"
    if app_py.is_file():
        text = app_py.read_text(encoding="utf-8", errors="replace")
        if "__main__" in text and "run(" in text:
            return "python app.py"
    return "python -m uvicorn app:app --host=127.0.0.1"


@detector("flask", Facet.BACKEND)
class FlaskDetector:
    def detect(self, root: Path) -> Proposal | None:
        package = _package(root)
        if not _any_dependency(root, package, "flask"):
            return None
        values: dict[str, JsonValue] = {
            "backend.runtime": "python>=3.11",
            "backend.entry": _flask_entry(root),
            "backend.sources": ["app.py", "src/**", "templates/**", "static/**", "requirements.txt"],
            "frontend.served_by": "backend",
            "requires": ["backend.process"],
        }
        if (root / "requirements.txt").is_file():
            values["backend.lock"] = "requirements.txt"
        return Proposal(
            detector="flask",
            facet=Facet.BACKEND,
            values=values,
            confidence=0.8,
            evidence=(Evidence("flask", "detected a Flask dependency"),),
        )


@detector("fastapi", Facet.BACKEND)
class FastApiDetector:
    def detect(self, root: Path) -> Proposal | None:
        package = _package(root)
        if not _any_dependency(root, package, "fastapi"):
            return None
        values: dict[str, JsonValue] = {
            "backend.runtime": "python>=3.11",
            "backend.entry": _fastapi_entry(root),
            "backend.sources": ["app.py", "src/**", "requirements.txt"],
            "requires": ["backend.process"],
        }
        if (root / "requirements.txt").is_file():
            values["backend.lock"] = "requirements.txt"
        return Proposal(
            detector="fastapi",
            facet=Facet.BACKEND,
            values=values,
            confidence=0.8,
            evidence=(Evidence("fastapi", "detected a FastAPI dependency"),),
        )


@detector("express", Facet.BACKEND)
class ExpressDetector:
    def detect(self, root: Path) -> Proposal | None:
        package = _package(root)
        if not _depends(package, "express"):
            return None
        entry = next((name for name in ("server.js", "index.js", "app.js") if (root / name).is_file()), "server.js")
        values: dict[str, JsonValue] = {
            "backend.runtime": "node>=20",
            "backend.entry": f"node {entry}",
            "backend.sources": [entry, "src/**", "lib/**", "public/**", "package.json", "package-lock.json"],
            "frontend.served_by": "backend",
            "requires": ["backend.process"],
        }
        if (root / "package-lock.json").is_file():
            values["backend.lock"] = "package-lock.json"
        return Proposal(
            detector="express",
            facet=Facet.BACKEND,
            values=values,
            confidence=0.8,
            evidence=(Evidence("package.json", "express dependency"), Evidence(entry, "http server entry")),
        )


@detector("python-http", Facet.BACKEND)
class PythonHttpDetector:
    def detect(self, root: Path) -> Proposal | None:
        for name in ("server.py", "app.py", "main.py"):
            path = root / name
            if not path.is_file():
                continue
            if "http.server" not in path.read_text(encoding="utf-8", errors="replace"):
                continue
            values: dict[str, JsonValue] = {
                "backend.runtime": "python>=3.11",
                "backend.entry": f"python {name}",
                "backend.sources": [name, "src/**", "static/**"],
                "frontend.served_by": "backend",
                "requires": ["backend.process"],
            }
            if (root / "requirements.txt").is_file():
                values["backend.lock"] = "requirements.txt"
            return Proposal(
                detector="python-http",
                facet=Facet.BACKEND,
                values=values,
                confidence=0.75,
                evidence=(Evidence(name, "uses http.server"),),
            )
        return None


@detector("node-http", Facet.BACKEND)
class NodeHttpDetector:
    def detect(self, root: Path) -> Proposal | None:
        for name in ("server.js", "index.js", "app.js"):
            path = root / name
            if not path.is_file():
                continue
            if "createServer" in path.read_text(encoding="utf-8", errors="replace"):
                return Proposal(
                    detector="node-http",
                    facet=Facet.BACKEND,
                    values={
                        "backend.runtime": "node>=20",
                        "backend.entry": f"node {name}",
                        "backend.sources": [name, "src/**", "package.json", "package-lock.json"],
                        "requires": ["backend.process"],
                    },
                    confidence=0.7,
                    evidence=(Evidence(name, "uses http.createServer"),),
                )
        return None


__all__ = [
    "ExpressDetector",
    "FastApiDetector",
    "FlaskDetector",
    "NodeHttpDetector",
    "PythonHttpDetector",
]
