from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TypeVar

from app_anything.kernel.marks import ContributionKind, marked
from app_anything.project.project import Project

P = TypeVar("P", bound=Callable[..., object])


class Fact:
    pass


def fact(provider: P) -> P:
    return marked(ContributionKind.FACT, None)(provider)


@dataclass(frozen=True, slots=True)
class FrontendFiles:
    dist: Path
    files: tuple[str, ...]
    index_html: str | None


def frontend_files(project: Project) -> FrontendFiles:
    dist = project.frontend_dist()
    if not dist.is_dir():
        return FrontendFiles(dist, (), None)
    files = tuple(sorted(str(path.relative_to(dist)) for path in dist.rglob("*") if path.is_file()))
    index = "index.html" if "index.html" in files else None
    return FrontendFiles(dist, files, index)


frontend_files_fact = fact(frontend_files)


__all__ = ["Fact", "FrontendFiles", "fact", "frontend_files", "frontend_files_fact"]
