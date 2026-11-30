import os
import shutil
from pathlib import Path

from app_anything.creators.external import ExternalCreator
from app_anything.kernel.errors import CreatorError
from app_anything.kernel.events import EventSink, PluginLoadFailed
from app_anything.kernel.marks import Contribution, ContributionKind

EXECUTABLE_PREFIX = "app-anything-create-"


def external_contributions(events: EventSink) -> tuple[Contribution, ...]:
    contributions: list[Contribution] = []
    for executable in _find_executables():
        creator = ExternalCreator(executable)
        try:
            info = creator.describe()
        except (CreatorError, OSError) as error:
            events.emit(PluginLoadFailed(executable.name, str(error)))
            continue
        contributions.append(Contribution(ContributionKind.CREATOR, info, creator, info.id, str(executable)))
    return tuple(contributions)


def _find_executables() -> tuple[Path, ...]:
    path_value = os.environ.get("PATH", "")
    found: dict[str, Path] = {}
    for directory in path_value.split(os.pathsep):
        folder = Path(directory)
        if not folder.is_dir():
            continue
        for candidate in folder.glob(f"{EXECUTABLE_PREFIX}*"):
            if candidate.name in found:
                continue
            if os.access(candidate, os.X_OK):
                found[candidate.name] = candidate
    return tuple(found[name] for name in sorted(found))


def on_path(name: str) -> Path | None:
    found = shutil.which(f"{EXECUTABLE_PREFIX}{name}")
    return Path(found) if found else None


__all__ = ["EXECUTABLE_PREFIX", "external_contributions", "on_path"]
