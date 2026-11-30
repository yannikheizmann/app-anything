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


@detector("static", Facet.FRONTEND)
class StaticDetector:
    def detect(self, root: Path) -> Proposal | None:
        for dist in (".", "public", "static", "www"):
            candidate = root if dist == "." else root / dist
            if (candidate / "index.html").is_file():
                return Proposal(
                    detector="static",
                    facet=Facet.FRONTEND,
                    values={"frontend.dist": dist},
                    confidence=0.7,
                    evidence=(Evidence(f"{dist}/index.html", "plain html entry"),),
                )
        return None


@detector("vite", Facet.FRONTEND)
class ViteDetector:
    def detect(self, root: Path) -> Proposal | None:
        package = _package(root)
        if not _depends(package, "vite"):
            return None
        config = next((path.name for path in root.iterdir() if path.name.startswith("vite.config.")), "")
        return Proposal(
            detector="vite",
            facet=Facet.FRONTEND,
            values={"frontend.dist": "dist", "frontend.build": "npm run build"},
            confidence=0.9,
            evidence=(Evidence(config or "package.json", "vite dependency"), Evidence("dist", "default outDir")),
        )


@detector("next-export", Facet.FRONTEND)
class NextExportDetector:
    def detect(self, root: Path) -> Proposal | None:
        package = _package(root)
        if not _depends(package, "next"):
            return None
        return Proposal(
            detector="next-export",
            facet=Facet.FRONTEND,
            values={"frontend.dist": "out", "frontend.build": "npm run build"},
            confidence=0.8,
            evidence=(Evidence("package.json", "next dependency"), Evidence("out", "static export output")),
        )


@detector("cra", Facet.FRONTEND)
class CreateReactAppDetector:
    def detect(self, root: Path) -> Proposal | None:
        package = _package(root)
        if not _depends(package, "react-scripts"):
            return None
        return Proposal(
            detector="cra",
            facet=Facet.FRONTEND,
            values={"frontend.dist": "build", "frontend.build": "npm run build"},
            confidence=0.8,
            evidence=(Evidence("package.json", "react-scripts dependency"), Evidence("build", "CRA output")),
        )


@detector("sveltekit-static", Facet.FRONTEND)
class SvelteKitStaticDetector:
    def detect(self, root: Path) -> Proposal | None:
        package = _package(root)
        if not _depends(package, "@sveltejs/kit"):
            return None
        return Proposal(
            detector="sveltekit-static",
            facet=Facet.FRONTEND,
            values={"frontend.dist": "build", "frontend.build": "npm run build"},
            confidence=0.7,
            evidence=(Evidence("package.json", "@sveltejs/kit dependency"), Evidence("build", "adapter-static output")),
        )


__all__ = [
    "CreateReactAppDetector",
    "NextExportDetector",
    "StaticDetector",
    "SvelteKitStaticDetector",
    "ViteDetector",
]
